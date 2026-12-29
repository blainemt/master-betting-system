# Kalshi broken alt-line ladders and slow repricing after injury news (scan of Wed Dec 23 2026)

Kalshi Market Scout. Written Dec 23 2026, about 10:45 AM PT. This follows the Dec 23 8:44 AM PT priority (relayed by Assistant Coach) to look for genuine mispriced locks where Kalshi sits around 40-60% because of stale pricing, slow news repricing or broken alt-line ladders.
Script: `research/market_scout/scan_ladders_and_news_2026-12-23.py`. It is read-only. Kalshi access is public GET only. The DB is opened with `mode=ro&immutable=1`.
No leftover hung `scan_ladders` process was found (`ps aux | grep scan_ladders` returned nothing), so nothing was killed.

**Bottom line: no genuine mispriced lock turned up in either part.**
- **Part A:** the live ladders contain 0 executable arbitrage locks. The nearest case is one pair of neighbouring rungs that touches at exactly $1.00 before fees, which loses money after fees.
- **Part B:** after a pregame "Out" report, the scratched player's own 40-65c props settle at a scalar value equal to the pre-news mid. Buying either side at the ask therefore loses the half-spread plus the fee: **-10.3% ROI on YES and -6.9% on NO** (n=115 rows, 14 player-events).
- Teammate props, moneylines, spreads and totals show no reliable post-news edge after fees. Every confidence interval except the own-prop and teammate-NO losses includes zero.

## Fees and scoring conventions
- **Centcent fee** (primary): `ceil_to_centicent(P + 0.07*P*(1-P)) - P`. At P=0.50 this is 1.75c; at P=0.40 it is 1.68c.
- **1-contract fee**: `ceil_to_cent(0.07*P*(1-P))`, which is 2c across the 40-65c zone.
- ROI is net profit divided by cost (ask plus fee), per contract, held to settlement.
- Confidence intervals are 95% cluster bootstraps. Clusters are player-game news events (4,000 reps, seed 20261223) or games for the controls.
- On NO legs the side ask is the NO ask (`no_ask` = 1 - yes_bid), never `ask_at_place`.

## Part A: live Kalshi broken alt-line ladders

**Data.** I reused the prior worker's live snapshot `/tmp/ms/open2.json`, fetched Dec 23 10:03 AM PT. It holds 9,963 open markets across NBA, NCAAMB, NHL and NFL series. The NHL spread, total and prop series returned 0 open markets at that time. I reran the ladder scan and got identical counts to `lad2.json`. I also checked locks with a separate implementation, which also found 0.

| item | count |
|---|---|
| ladders (>=2 "greater" rungs, same event and player/team) | 1,532 (9,659 rungs, 9,569 two-sided) |
| rung-pair checks | 46,488 |
| **executable locks** (YES ask on easier rung < YES bid on harder rung) | **0** |
| pairs that touch exactly (easier ask = harder bid) | 1 |
| ask inversions between adjacent rungs (harder rung's YES ask > easier rung's) | 17 (1 with a rung in the 40-65c zone) |
| bid inversions between adjacent rungs | 13 (6 with a rung in the 40-65c zone) |
| "stale vs adjacent" flags (>=5c) | 0 |
| convexity/interpolation dips >=3c | 1,347 (235 in the 40-65c zone) |
| "adjacent cross" flags | 6,344. This is **not a glitch count**: the flag fires whenever the ladder's normal downward slope is bigger than the spread. Buying YES on the harder rung plus NO on the easier rung loses both if the result lands between the strikes, so it is never a lock. |

**The touching pair.** `KXNCAAMBTOTAL-26DEC23GTWNCONN-150` (over 149.5): YES ask 0.40, with 6,920 contracts resting. `...-151` (over 150.5): YES bid 0.40, with 47,445 contracts. Buying YES on 150 plus NO on 151 costs 0.40 + 0.60 = **$1.00 before fees**. Fees are 3.36c per pair at centcent rounding, or 4c for 1-contract orders. It was still touching at 10:33 AM PT (150: 0.39/0.40; 151: 0.40/0.41). This is also the only 40-65c ask inversion: the 150 ask is 0.40 and the 151 ask is 0.41.

**Ask inversions** are 1-2c (one is 5c) and sit almost entirely at the tails (2-9c asks). In every case the easier rung's ask is still above the harder rung's bid, by 2-10c, so none can be locked. Examples:
- `KXNBASPREAD-26DEC25OKCMIN-OKC27` YES ask 0.03 vs `-OKC29` YES ask 0.05.
- Eight `KXNFLTEAMTOTAL` 38.5 vs 42.5 pairs, for example `...-26DEC27CLEBAL-CLE39` at 0.03 vs `-CLE43` at 0.05.

**Bid inversions** in the zone are spread artifacts, not locks:
- `KXNFLRSHYDS-26DEC27LACMIA-LACJHERBERT10-20`: bid 0.43, ask 0.62.
- `...-25`: bid 0.46, ask 0.55.
- The asks are still monotone, and the easier ask is 16c above the harder bid.

**Convexity flags are mostly the normal shape of the ladder, not mispricing.** A count stat's survival curve bends, so a middle rung sitting below the straight line between its neighbours is expected. For example, `KXNBAAST-26DEC23PORBOS-PORSCISSOKO91`: 2+ at 0.52, 4+ at 0.11, 6+ at 0.03. The straight-line value is 0.275, but that is not a fair price. In the 40-65c zone the largest dip against the neighbours' bids is 5.5c, for example `KXNBAREB-26DEC23CHAORL-CHACWHITE3-4` YES ask 0.41 against a bid-interpolated 0.465. A butterfly (buy the middle rung, sell the wings) loses if the stat lands between the lower and middle strikes, so it is not riskless. These flags are not locks, and treating them as edge would be a modelling bet.

**Part A verdict:** no broken-ladder lock on the Dec 23 10:03 AM PT book. Confidence is high for that snapshot. It is one snapshot, so a lock could appear briefly between polls.

## Part B: slow-repricing 40-65c asks after lineup/injury news

**Data.** `research/line_movement/shadow_logger/shadow_quotes.db` holds 60-second Kalshi quotes from Dec 8-21 PT. The logger finished its scheduled run and stopped on Dec 22. Tables used: `news_events`, `meta_ticker`, and `kalshi_quotes`, which is indexed on `(tid, ts)`. `book_quotes` (12.2M rows, indexed only on `(sport, ts)`) was **not** queried. The whole Part B run takes about 11 seconds.

**Event build.**
- 465 `espn_injuries` rows with new='Out'.
- Kept rows where the player's team has a game tipping within 30h after publish: 375.
- Deduplicated to the first 'Out' row per player-game: **278 player-game events**.
- **77** of those had a Kalshi quote no more than 15 minutes old at publish time (56 NBA, 21 NHL). The logger mostly records from T-3h, so earlier news has no quotes.
- 76 events produced at least one 40-65c side-ask row. That gives 5,485 rows across both sides and all roles.
- Median lag from ESPN publish to our detection was 9.5 minutes for covered events. Results are reported on the publish clock, with the detect clock (the earliest time we could act) as a check.

**News-quality caveat.** The ESPN `new`='Out' status sometimes contradicts the item text. Of the 77 covered events:
- 11 have text saying "questionable", for example Haliburton and Isaiah Joe on Dec 13 and Dec 16. Both still settled as DNP.
- 7 have a first row whose old status was already 'Out'.
- 18 NHL events carry only the status "out", with no text.

"Clean" below means a fresh status change whose text says out (or is status-only): 59 of 77.

### Lag timings (publish clock, both sides pooled per role)

| role | rows / events | first >=1c bid or ask move, median lag | first >=2c ask move, median lag (share moved) | 50% convergence, median (rows with abs move >=3c) | ask unchanged at +5m / +15m | median spread t0 -> +15m |
|---|---|---|---|---|---|---|
| scratched player's own props | 115 / 14 | 1.9 min | 9.2 min (99/115) | 25.6 min (76) | 62/115 / 31/115 | 3c -> 6c |
| teammates' props | 1,625 / 46 | 7.2 min | 40.3 min (910/1,625) | 14.1 min (146) | 1,232/1,625 / 987/1,568 | 1c -> 1c |
| opponents' props | 1,811 / 47 | 14.4 min | 43.4 min (889/1,811) | 22.3 min (147) | 1,501/1,811 / 1,285/1,748 | 1c -> 1c |
| own team moneyline | 74 / 43 | 9.5 min | 32.3 min (23/74) | 18.3 min (7) | 60/74 / 43/64 | 1c -> 1c |
| opponent moneyline | 75 / 43 | 6.7 min | 28.8 min (32/75) | 17.3 min (7) | 56/75 / 37/65 | 1c -> 1c |
| game totals | 576 / 74 | 9.6 min | 47.0 min (348/576) | 17.5 min (75) | 470/576 / 356/554 | 1c -> 1c |

- On the detect clock, the own-prop first >=1c move comes a median 4.5 minutes after detection, and the first >=2c ask move 7.7 minutes after.
- Game lines barely reprice after these reports. From t0 to tip, the own-team moneyline YES mid moves -0.9c on average (mean absolute move 1.5c). Only 14% of rows move 3c or more by tip.
- The "first move" lags include ordinary quote noise. Only the own-prop markets show a clear news reaction, and that reaction is mostly the spread widening.

### Settled net edge after fees (buy at the t0 ask, hold to settlement; publish clock)

Settlements come from the public Kalshi API `GET /markets?tickers=`. Scalar results use `settlement_value_dollars`.

| buy | n rows | events | ROI after centcent fee | ROI after 1-contract fee | 95% CI (centcent) |
|---|---|---|---|---|---|
| scratched player's own prop YES | 57 | 14 | **-10.3%** | -10.8% | [-14.1%, -6.8%] |
| scratched player's own prop NO | 58 | 14 | **-6.9%** | -7.4% | [-8.3%, -5.8%] |
| own prop YES, clean news only | 41 | 11 | -10.4% | -10.9% | [-15.4%, -5.6%] |
| teammate prop YES | 796 | 46 | +1.7% | +1.1% | [-5.0%, +8.6%] |
| teammate prop NO | 829 | 46 | -12.0% | -12.5% | [-19.3%, -5.0%] |
| opponent prop YES | 899 | 47 | +0.2% | -0.3% | [-7.9%, +8.5%] |
| own team ML NO (fade the team) | 38 | 38 | +9.6% | +9.0% | [-19.3%, +37.2%] |
| opponent ML YES | 38 | 38 | +9.2% | +8.6% | [-19.6%, +36.6%] |
| own team ML NO, clean news only | 28 | 28 | +21.7% | +21.0% | [-9.9%, +49.7%] |
| game total YES (over) | 288 | 74 | +12.7% | +12.1% | [-10.0%, +34.9%] |
| game total NO (under) | 288 | 74 | -21.8% | -22.2% | [-43.5%, +0.1%] |

On the detect clock the own-prop results are YES -10.7% (n=50, 12 events) and NO -6.1% (n=53).

**Why the own props lose.** All 115 own-prop rows (64 tickers, 14 player-events, all NBA) settled **scalar** as DNP: "Confirmed DNP" or "Sleeper OUT in Q2 or later". The settlement equals the pre-news mid: payoff minus the t0 side mid averages -0.13c, median 0.0c. The ask sits above that mid, so either side pays the half-spread plus about 1.7c of fee. Every one of the 14 player-events lost on average, from -2.4c to -9.7c per contract. Later quotes do not help a buyer: by tip the median own-prop spread is 22c, and the tip mid is still at the settlement (mean -0.4c).

**Game-line and total positives are noise.**
- Buying the opponent ML or fading the team fits the expected direction, but the CI runs from -10% to +50% on 28 clean events. Moneylines moved less than 1c on average, so this is outcome variance, not a stale price being captured.
- The totals "over" result is not specific to news. In games with no Out event, at tip-70min, overs returned -24.4% (n=60, 29 games) and unders +20.9%. The sign flips between samples, which is what variance looks like.

### Timestamped examples (all times PT)

1. **Payton Pritchard OUT, Sun Dec 13.** Published 7:25 AM, detected 7:31 AM, tip 12:00 PM.
   - `KXNBA3PT-26DEC13BOSBKN-BOSPPRITCHARD11-3` YES ask/bid: 0.47/0.46 at t0, +1m and +5m. At +15m it was 0.54/0.45.
   - First >=1c move came at 7.3 min, and the first >=2c ask move at 7.3 min.
   - Settled scalar 0.47. Buying YES at 0.47 nets -1.75c per contract after fee.
   - `KXNBAREB-...-4` YES went from 0.41/0.36 at t0 to 0.99/0.07 at tip and settled 0.36. The ask drifted up while the fair value stayed put.
2. **Paul George OUT, Dec 13.** Published 10:54 AM, detected 11:02 AM.
   - `KXNBAREB-26DEC13BOSBKN-BOSPGEORGE13-6` YES ask fell from 0.59 to 0.49 within about 6 seconds, with the bid at 0.39.
   - It settled scalar 0.41, so buying YES at 0.59 nets -19.7c.
3. **Stephen Curry OUT, Dec 16.** Published 1:34 PM, detected 1:46 PM, tip 4:00 PM.
   - `KXNBAPTS-26DEC16GSWIND-GSWSCURRY30-25` YES: 0.61/0.58 at t0, 0.62/0.59 at +5m, 0.68/0.59 at +15m, 0.79/0.55 at tip.
   - First >=2c ask move at 10.4 min.
   - Settled scalar 0.59. Buying at 0.61 nets -3.7c. Only 1 contract was resting at the t0 ask.
4. **Day'Ron Sharpe OUT, Dec 21.** Published 1:38 PM, detected 1:53 PM.
   - `KXNBAPTS-26DEC21PORBKN-BKNDSHARPE20-10` YES: 0.57/0.49 at t0, 0.50/0.48 at +5m, 0.99/0.23 at +60m.
   - Settled scalar 0.51. Buying at 0.57 nets -7.7c.
5. **Slow teammate drift: Collin Murray-Boyles OUT, Dec 13.** Published 11:13 AM.
   - Teammate `KXNBAPRA-26DEC13TOROKC-TORJWALTER14-15` YES stayed at 0.53/0.52 through +15m. The first >=2c ask move came at 50.6 min, and the price was 0.61/0.60 at +60m.
   - It settled YES, so buying at 0.53 nets +45.3c. That is one outcome, not evidence of edge: across all teammate YES rows the ROI is +1.7% with a CI that includes 0.
6. **Moneyline, Meleek Thomas OUT (CLE), Dec 10.** Published 3:15 PM, detected 3:21 PM.
   - `KXNBAGAME-26DEC10CLEMIA-MIA` YES: 0.51/0.50 at t0 and +5m, 0.56/0.55 at +15m.
   - First >=2c ask move at 6.3 min. MIA won, so buying at 0.51 nets +47.3c. Again this is one outcome.

### Reconciliation with H10b (rejected Dec 16)
- H10b bought the scratched player's prop when ask plus fee sat at least 1c inside the pre-news mid. It scored 16 markets, 4 player-events, -25.2% ROI, and its triggers were in-game exits or post-tip scratches.
- This scan agrees and extends it to pregame news. Pregame, the DNP scalar lands on the pre-news mid, and the ask is above the mid by construction. So a 40-65c ask on a scratched player's prop is not stale in the buyer's favour. It is correctly priced, give or take the spread.
- The apparent post-news "moves" in own-prop asks are mostly the spread widening, not fair value moving.
- This line stays closed. Do not buy or fade a scratched player's own props after pregame Out news.

## Limits
- Part A is one snapshot (10:03 AM PT).
- Part B covers only news that landed while the shadow logger was quoting, mostly T-3h to tip, Dec 8-21. News 3-30h before tip is mostly unmeasured.
- Quote resolution is about 60 seconds.
- Lags are measured from the ESPN item timestamp, which can trail the first public report.
- There are only 14 own-prop player-events, all NBA.
- No fills were involved; scoring uses posted asks.

## Recommended next steps (hand-offs)
- **Strategy Lab / Bet Placer:** do not add a scratched-player-prop rule, a ladder-convexity rule or a post-Out moneyline fade. None has positive net edge with a CI above zero.
- **Model Researcher:** if the opponent-ML / fade-own-team direction (+21.7% clean, CI [-9.9%, +49.7%], 28 events) is worth more data, it needs a forward sample of about 100 or more events. Treat it as unproven.
- **Data:** the shadow logger has stopped since Dec 22. Any new news-lag study needs a new quote capture. This is a note only; I did not start anything.
