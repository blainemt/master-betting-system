# New markets: ranked scan (New Markets Scout)

**Written:** Wed Dec 9 2026, 1:41 AM PT (data pulled 12:50-1:40 AM PT). **Owner from Dec 9:** Edge Scout (merge, see POINTER.md).
Paper research only. No bets, no orders, no live DBs, no external sends. Every number below comes from
`data/calibration_summary.json` / `.txt` (built by `analyze_calib.py`), `data/fd_closing_calibration.json`
(`fd_calib.py`), `tennis_heavyfav_check.py` and `data/liquidity_snapshot_2026-12-09.txt` (`kalshi_liquidity.py`).

## Bottom line
- **No new market is soft at the price level.** At the pregame mid, Kalshi prices in soccer, tennis, UFC, esports and NCAA women's
  basketball are calibrated (FLB slope ~1.0 everywhere with n > 1,000). Buying the favourite side at the executable ask plus the
  taker fee (0.07 x a x (1-a)) loses about 0-3 cents per $1 contract in nearly every bucket. The same holds for the soccer closing
  odds check (Pinnacle de-vigged 1X2, n=2,301 outcomes, FLB slope 1.09).
- So **a new market only pays if our model's per-leg hit rate beats the executable price**. Ranking = (how often a cheap model can
  find legs whose true p > ask + fee) x (how fast we can build and OOS-test it) x (combo eligibility and depth).
- **The best lead, still unproven:** heavy tennis favourites (favourite mid >= 0.90) hit 0.958 against a 0.939 all-in cost:
  +1.5 cents per contract, n=457 matches, 95% CI [-0.4, +3.3] cents. It is not significant. It comes from WTA, Challenger and ITF
  (ATP tour is -5.5 cents on n=34) and mostly from Nov-Dec. It is the right shape for Blaine's 80%+ safe-leg parlays, so it is
  #1 as a **theory to preregister**, not as an edge.

## Ranked table (best first)

| # | Market (Kalshi series) | Liquidity, Dec 9 ~1 AM PT snapshot | Combo support | Dabble | Free data | Build time (v1) | Calibration check (pregame mid ~6 h before close; exec = ask + fee) |
|---|---|---|---|---|---|---|---|
| 1 | **Tennis match winner**: ATP Challenger (KXATPCHALLENGERMATCH), ITF (KXITFMATCH/KXITFWMATCH), ATP/WTA tour (KXATPMATCH/KXWTAMATCH) | Challenger: 54 open mkts/27 matches, median spread 1c (96% <= 2c), 311k vol, 24h vol 310k. ITF: 172 mkts/86 matches, spread 2c, 531k vol. ATP tour: 24 mkts, spread 8c (off-season). WTA: 0 open (off-season; AO Jan 2027) | Yes: cross-category collection lists ITF W 58 / ITF M 56 / Challenger 30 / ATP 12 events (+ Challenger/ITF doubles) | Men's Tennis: aces and total games props (allowMulti=false) | Kalshi's own settled history (thousands of matches with player names, free, no auth) for Elo; tennis-data.co.uk odds (curl gets HTTP 500 from the box; WebFetch works, truncated at 100 KB); Sackmann tennis_atp GitHub returns 404 now | 8-12 h | Tour n=4,430 mkts/2,215 matches (Aug 3-Nov 22 2026): Brier 0.2032, LL 0.590, FLB slope 1.02 [0.92, 1.11]. Challenger n=2,828/1,414 (Nov 6-Dec 9): Brier 0.1873, slope 1.05 [0.93, 1.18]. ITF n=1,808/904 (Nov 24-Dec 9): Brier 0.1658, slope 1.08 [0.94, 1.21]. **Fav mid >= 0.90, one leg per match: n=457, cost 0.939, hit 0.958, EV +1.5c [-0.4, +3.3]**. By tier: WTA +3.6c (87), Challenger +1.6c (156), ITF +1.8c (180), ATP -5.5c (34). Fav 0.80-0.90: n=719, -0.3c [-2.9, +2.3] |
| 2 | **NCAA women's basketball** game winner (KXNCAAWBGAME, plus SPREAD/TOTAL) | 236 open mkts/118 games, median spread 3c (36% <= 2c), 211k vol | Yes: 119 game events + 15 spread + 15 total in the cross-category collection (largest non-NFL/NBA/NHL/CBB block) | Listed on Nov 14 (COACH_NOTES_dabble16); not in today's feed | ESPN public scoreboard/summary JSON (women's college basketball), NCAA stats, Her Hoop Stats free pages, Massey ratings. Repo already has the men's CBB pipeline (research/cbb/) to clone; scripts/real_kalshi_leg_loader.py already tags KXNCAAWB as "cbbw" but no model exists | 6-10 h (clone CBB) | n=2,632 mkts/1,327 games (Nov 6-Dec 9): Brier 0.1398, LL 0.430, slope 1.09 [0.98, 1.21]. Fav 0.80-0.90 hit 0.879 vs cost 0.862 (+0.9c [-3.7, +4.5], n=530); **fav >= 0.90: one leg per game n=428, cost 0.958, hit 0.965, +0.4c [-1.3, +2.1]**. Many 95%+ legs every night, priced about fair: good parlay filler if a model can screen out the losers |
| 3 | **Soccer** 1X2 + totals/BTTS/spreads/corners: EPL, UCL, LaLiga, Serie A, Bundesliga, Ligue 1, EFL Championship, MLS (KX<LG>GAME/TOTAL/BTTS/SPREAD/CORNERS/1H...) | UCL: 27 mkts, spread 1c, **2.12M vol** (deepest). LaLiga 306k, EPL 87k, EFL Champ 55k, Serie A 8k, Bundesliga 12k, Ligue 1 1k. EPL totals/BTTS/spreads thin (1-4k). MLS: 2 events left (MLS Cup), back late Feb 2027 | Yes, widest menu: EPL 10 games x GAME/SPREAD/TOTAL/BTTS/CORNERS/TCORNERS; UCL 9 x 11 market types incl. 1H, SCORE, TEAMTOTAL; LaLiga, Serie A, Bundesliga, Ligue 1, EFL Champ, MLS | UCL only: player goals/assists/shots/SOT/fouls/fouls won/tackles/cards, 146 markets on 2 fixtures, allowMulti=true | football-data.co.uk closing odds + results (curl HTTP 500 from box; WebFetch works, truncated at ~180 matches per file); understat xG (top 5); fbref; openfootball; Kalshi settled history | 16-24 h for Dixon-Coles + xG on 1X2/totals; +12 h for Dabble UCL player props | 1X2 top-5 n=6,149 mkts/2,050 games (Aug 15 2025-Dec 7 2026): Brier 0.1928, LL 0.569, slope 1.03 [0.94, 1.14]; fav 0.70-1.00 n=3,625 EV -1.5c [-2.7, -0.3]. UCL n=1,109/370: slope 1.05, fav 0.80-0.90 +1.9c [-1.9, +5.4]. MLS n=1,830/610: slope 0.97. Totals+BTTS+spreads (5 comps, Oct 10-Dec 8) n=3,275/779: slope 0.95, fav 0.70-1.00 **-2.1c [-3.7, -0.5]**. Draws n=3,029: YES draw -1.6c [-3.2, -0.1], NO draw 0.70-0.80 -3.0c (both sides lose). EPL draws YES hit 0.281 vs ask 0.251 (n=520; post-hoc, other leagues negative). Bookmaker check: Pinnacle closing 1X2 de-vigged n=2,301 outcomes/767 matches: Brier 0.1889, slope 1.09; O/U 2.5 n=764, slope 1.08 |
| 4 | **UFC** fight winner (KXUFCFIGHT) | 26 mkts/13 fights, spread 1c (100% <= 2c), 538k vol, OI 476k | Yes: 13 fight events in cross-category collection | UFC: significant-strikes props (allowMulti=false) | ufcstats.com fight/fighter stats (scrape, free); Kalshi settled history; Sherdog/Tapology | 10-16 h | n=1,539 mkts/770 fights (Jun 2025-Dec 5 2026): Brier 0.2039, LL 0.595, slope 1.04 [0.85, 1.23]. Fav 0.80-1.00 one per fight: n=125, cost 0.853, hit 0.872, +1.0c [-4.7, +6.8]. Fav 0.55-0.75: n=463, -0.2c [-4.7, +4.1]. ~12 fights/week, so OOS is slow |
| 5 | **Esports**: Dota 2 (KXDOTA2GAME) and CS2 (KXCS2GAME) | CS2 54 mkts, spread 2c (65% <= 2c), 73k; Dota2 26 mkts, 2c, 18k; Valorant 14 mkts 3c, 191k; LoL 0 open | CS2 4 + Dota2 4 events in the collection; LoL/Valorant not listed | Dota 2: player kills by game (allowMulti=true) | OpenDota API (free, Dota 2); Liquipedia; HLTV (CS2, scrape-protected); PandaScore free tier | 12-20 h | Pooled n=7,646 mkts/3,824 matches (Aug-Dec 2026): Brier 0.2026, slope 1.08 [0.99, 1.16]. Spreads hurt: fav 0.50-0.70 at exec -6.1c [-8.4, -4.1]; fav 0.70-1.00 -1.3c [-3.7, +0.8]; fav >= 0.90 +0.9c (n=158) |
| 6 | Golf (KXPGATOUR, KXPGAR1LEAD, DP World) | PGA 229 mkts/3 events, 5.1M vol (outrights/top-N) | Yes (1 event each) | none | DataGolf free bits, PGA Tour stats | 16-24 h | n=114 mkts/9 events: too few. Off-season until January |
| 7 | WNBA (KXWNBAGAME) | 0 open; season returns ~May 2027 | not now | none | WNBA stats API, ESPN | 8-12 h (clone NBA) | n=3, nothing usable. Revisit April 2027 |
| 8 | Non-sports combo legs: S&P/Nasdaq daily range (KXINXU, KXNASDAQ100U), crypto daily/15-min (KXBTCD, KXBTC15M...), commodities/FX 15-min | INXU 490 mkts, **median spread 14c**; BTCD 318 mkts, 1c, 3.4M vol | Yes: INXU 7, NASDAQ100U 7, BTCD/ETHD 2, ~30 15-min series 3-4 each. **Weather (KXHIGH*) is not in the combo collection** | none | FRED, Yahoo/Stooq prices, Coinbase/Binance public APIs, NOAA/NWS | 6-10 h (vol-based pricing) | INXU n=827 mkts but only 27 events/5 days: slope 1.65 (longshots overpriced) but 14-18c spreads eat it. BTCD hourly markets have no candle 6 h before close (n=0 by this method). NYC high temp n=28. Not a priority |

Full bucket tables are in the next section; liquidity snapshot in `data/liquidity_snapshot_2026-12-09.txt` (about 12:55 AM PT).

## Calibration by bucket (YES side, pregame mid)
Cell = n / mean mid / realized YES rate. Bucket by mid of the YES contract, so the two player markets in a match contribute one low and one high cell.

| Group | 0.0-0.1 | 0.1-0.2 | 0.2-0.3 | 0.3-0.4 | 0.4-0.5 | 0.5-0.6 | 0.6-0.7 | 0.7-0.8 | 0.8-0.9 | 0.9-1.0 |
|---|---|---|---|---|---|---|---|---|---|---|
| Tennis ATP/WTA tour | 115/0.07/0.05 | 275/0.15/0.16 | 475/0.25/0.23 | 652/0.35/0.37 | 689/0.45/0.48 | 685/0.55/0.51 | 657/0.65/0.64 | 479/0.75/0.76 | 278/0.84/0.84 | 118/0.93/0.95 |
| Tennis ATP Challenger | 155/0.06/0.04 | 211/0.15/0.16 | 327/0.25/0.23 | 364/0.35/0.38 | 357/0.45/0.45 | 360/0.55/0.56 | 371/0.65/0.62 | 313/0.75/0.77 | 212/0.84/0.85 | 152/0.94/0.96 |
| Tennis ITF (men's) | 170/0.06/0.04 | 190/0.15/0.12 | 193/0.25/0.25 | 166/0.35/0.43 | 200/0.45/0.43 | 178/0.55/0.58 | 172/0.65/0.58 | 181/0.75/0.75 | 190/0.85/0.90 | 160/0.93/0.96 |
| NCAA women's basketball | 406/0.05/0.03 | 267/0.15/0.11 | 229/0.25/0.25 | 217/0.35/0.37 | 199/0.45/0.44 | 201/0.55/0.57 | 225/0.65/0.64 | 215/0.75/0.76 | 266/0.85/0.88 | 396/0.95/0.96 |
| Soccer 1X2 top-5 EU | 213/0.07/0.06 | 897/0.16/0.15 | 2268/0.26/0.26 | 1058/0.34/0.32 | 684/0.45/0.47 | 454/0.55/0.51 | 324/0.65/0.66 | 164/0.75/0.79 | 71/0.84/0.89 | 9/0.92/0.78 |
| UCL 1X2 | 91/0.07/0.10 | 219/0.16/0.12 | 349/0.25/0.23 | 112/0.35/0.39 | 101/0.45/0.45 | 77/0.55/0.65 | 65/0.65/0.58 | 54/0.75/0.69 | 29/0.85/0.90 | 9/0.92/1.00 |
| MLS 1X2 | 8/0.09/0.12 | 233/0.17/0.16 | 766/0.25/0.26 | 290/0.35/0.32 | 241/0.45/0.45 | 169/0.55/0.54 | 94/0.65/0.65 | 28/0.74/0.68 | 1/0.89/1.00 | - |
| Soccer totals/BTTS/spreads (5 comps) | 510/0.06/0.07 | 510/0.14/0.14 | 330/0.25/0.25 | 258/0.35/0.35 | 225/0.45/0.42 | 295/0.55/0.56 | 249/0.65/0.64 | 210/0.75/0.75 | 247/0.85/0.81 | 440/0.95/0.94 |
| UFC | 9/0.08/0.22 | 111/0.16/0.12 | 186/0.25/0.25 | 235/0.35/0.36 | 227/0.45/0.37 | 224/0.55/0.62 | 241/0.65/0.64 | 178/0.75/0.75 | 113/0.84/0.88 | 11/0.92/0.82 |
| Esports pooled | 136/0.07/0.04 | 518/0.15/0.16 | 826/0.25/0.23 | 1019/0.35/0.34 | 1338/0.45/0.45 | 1313/0.55/0.55 | 1023/0.65/0.67 | 761/0.75/0.77 | 530/0.84/0.84 | 132/0.93/0.96 |

## Why each rank (short)
1. **Tennis**: the only place where heavy favourites hit above price on a few hundred matches, across three tiers. Matches run
   every day of the year (Challenger/ITF through December), spreads are 1-2c, it is combo-eligible, and Elo models are
   well understood and fast to build. Kalshi's own settled markets give a free results history. Risks: retirements and walkovers
   (check Kalshi's rule), thin ITF books, ATP tour heavy favourites were negative.
2. **NCAA women's basketball**: hundreds of games a week, more 90%+ legs than any other new market, combo-eligible, and the
   fastest build because the men's CBB code can be cloned. Prices are fair, so the gain comes only from a model that drops the
   ~4% of heavy favourites that lose (blowout margin, roster and travel features).
3. **Soccer**: the deepest books and the widest combo menu (UCL has 11 market types per game), plus Dabble UCL player props, but
   1X2 and totals are efficient and soccer favourites lose about 1.5-2c per contract at exec. The model is worth building for the
   Dabble UCL props (pick'em at a fixed 0.5345 break-even per leg) and for alt totals. It is the longest build.
4. **UFC**: deep for its size and calibrated. Few fights a week means slow OOS. Dabble significant-strikes props can't be
   multi'd in one fixture.
5. **Esports**: 2c spreads plus fees make mid-priced favourites cost about 6c. Only Dota 2/CS2 are combo-eligible. OpenDota makes
   Dota cheap to model; CS2 data is harder.

## Recommended next steps (Edge Scout leaderboard intake, each needs a frozen prereg before scoring)
1. **Tennis heavy favourite (new theory):** freeze the rule "favourite mid >= 0.90, WTA/Challenger/ITF, price = ask at T-6 h
   (or placement time), one leg per match" before Dec 10 matches. Score per-leg hit vs ask + fee on matches settling after the
   freeze. Gate: >= 300 legs (~2 weeks at the current pace), CI lower > 0. Then build the Elo model (plan below) and test whether
   model-screened legs beat the raw rule.
2. **NCAAWB heavy favourite + model screen:** freeze the same per-leg test for NCAAWB fav >= 0.90 now (pure market baseline), then
   clone research/cbb into a cbbw model and test whether the model's 0.90+ subset beats price.
3. **Soccer:** Dixon-Coles/xG model for UCL + top-5 totals and 1X2; first scored target is the Dabble UCL player props, because the
   Kalshi soccer lines are efficient.
4. Before any leg type enters a real ticket: Kalshi Market Scout confirms depth and RFQ quotes for these legs in combos (the large-
   parlay maker markup in research/market_scout/LARGE_PARLAY_PRICING.md applies to these legs too).

## Build plans for the top 3 (sent to Grok Bot)
**1. Tennis (8-12 h v1).** Data: Kalshi settled KXATPMATCH/KXWTAMATCH/KXATPCHALLENGERMATCH/KXITFMATCH(W) history (event
tickers + titles give players, date, result); tennis-data.co.uk yearly odds/results via WebFetch (best effort); Kalshi
candlesticks for pregame price. Features: surface-specific Elo (538-style K decay by match count), tier, recent form (last 10),
days rest, match count in the last 14 days (fatigue), home nation, and market mid as a prior. Model: logistic blend of Elo
p and market logit (market-anchored, like research/cbb/market_anchor.py), calibrated by isotonic regression on a time split.
Validation: walk-forward by week; holdout = matches after the freeze; per-leg test = model-selected legs hit vs ask + fee,
match-clustered CI; report Brier/log loss vs market.
**2. NCAA women's basketball (6-10 h).** Data: ESPN women's college basketball scoreboard + box JSON (free), Kalshi
KXNCAAWBGAME/SPREAD/TOTAL history and candles. Features: adjusted efficiency ratings (points per possession, margin-based
Massey/ridge), home court, rest, travel, pace, recent form, and conference vs non-conference. Model: clone research/cbb
model.py/prepare.py into a cbbw variant, normal margin model -> win/spread/total probabilities, market-anchored blend.
Validation: same CBB harness (evaluate.py, reliability tables), walk-forward from Nov 6; per-leg test on 0.80+ legs vs
ask + fee.
**3. Soccer (16-24 h, +12 h for Dabble props).** Data: football-data.co.uk results + closing odds (WebFetch), understat xG
for the top 5, Kalshi KX<LG>GAME/TOTAL/BTTS/SPREAD history; for Dabble UCL props, player shots/SOT/fouls/tackles from fbref or
understat. Features: Dixon-Coles attack/defence with time decay, xG-based ratings, home advantage, rest days and fixture
congestion (UCL midweek), lineup news. Model: bivariate Poisson / Dixon-Coles score matrix that prices 1X2, totals, BTTS and
spreads together, blended with the market; player props by a Poisson rate x expected minutes. Validation: walk-forward by
matchweek; per-leg test vs Kalshi ask + fee and vs Dabble 0.5345 per-leg break-even.

## Kalshi combos: how they work (as observed Dec 9)
- Combos are multivariate events (MVE). `GET /trade-api/v2/multivariate_event_collections` lists collections. The cross-category
  collection `KXMVECROSSCATEGORY-R` (open Dec 9 02:43 UTC to Dec 23) lists 1,933 associated events from 197 series, and there
  are 1-miss / 2-miss variants (`-1MISS-R`, `-2MISS-R`: "allowed_leg_misses"). Each associated event carries `size_max` and
  `is_yes_only`. Pricing is by RFQ to makers (see research/market_scout/LARGE_PARLAY_PRICING.md).
- Eligible-series counts used in this scan are in the table above (raw list:
  `data/combo_eligible_series_2026-12-09.json`).

## Data and method notes
- Kalshi public API, no auth: settled markets after the Oct 10 2026 cutoff from `/markets?status=settled` plus batch
  `/markets/candlesticks`; older ones from `/historical/markets` plus `/historical/markets/{ticker}/candlesticks`. Pregame price =
  close of the last hourly candle ending >= 6 h before `close_time` (close_time = actual early close, i.e. the end of the
  match). This is an "early" price (soccer ~4 h before kick-off), which matches Blaine's place-early rule. Markets with no
  two-sided quote at that time were dropped.
- Caps: <= 1,500 historical + <= 3,000 recent markets per series (CS2 and some chunks lost to the API's 10,000-candle limit,
  logged in the run). Tennis tour history covers Aug 3-Nov 22 2026 only (1,500 cap); EPL and others go back to Aug 2025.
- Metrics: Brier and log loss of the mid; calibration by 0.1 bucket of mid; FLB slope = logistic regression of outcome on
  logit(mid) (slope > 1 = favourites underpriced, longshots overpriced), event-clustered bootstrap CI. Per-leg test =
  favourite side of each market (YES at ask if mid >= 0.5, else NO at 1 - bid), hit rate vs cost + 0.07 x c x (1-c), event-
  clustered bootstrap. In two-way markets both routes are the same bet, so "one leg per match" numbers keep only the cheaper one.
- This is out of sample for the market (nothing was fitted). The buckets are post-hoc, many cells were looked at (~100), so
  a single positive cell (e.g. EPL totals 0.80-0.90 +5.2c [0.1, 9.5]) is not evidence; it did not replicate across 5 comps
  (-3.6c). Only preregistered forward tests count (Edge Scout OOS standard).
- Bookmaker check: football-data.co.uk partial season files (E0 2023-24, 2024-25, 2025-26, SP1 2024-25; first ~175-217 matches
  each, because the fetch truncates at 100 KB).
- Dabble: public read-only feed `api.dabble.com/competitions/active` + `/frontend-api/competitions/{id}/sport-fixtures`, as in
  research/dabble_tracking/builders/*/fetch_dabble.py. 13 active competitions at ~1 AM PT Dec 9: NFL, NBA, NHL, CFB, CBB, UFC,
  Men's Tennis, UCL, NBL, Dota 2, PDC Darts, BBL and T20W cricket. No login.

## Files
- `kalshi_calib.py`: pulls settled markets and pregame candles (recent and historical modes).
- `analyze_calib.py`: calibration, FLB and per-leg summaries -> `data/calibration_summary.json|txt`.
- `tennis_heavyfav_check.py`: tier and month split for the tennis lead.
- `fd_calib.py`: bookmaker closing-odds calibration -> `data/fd_closing_calibration.json`.
- `kalshi_liquidity.py`: open-market liquidity snapshot -> `data/liquidity_snapshot_2026-12-09.txt`.
- `data/calib*_*.csv.gz`: per-market rows (ticker, close time, bid/ask/mid, outcome, volume), gzipped.
- `data/combo_eligible_series_2026-12-09.json`: combo-collection eligible events by series.
- `data/fd_partial/*.csv.gz`: partial football-data.co.uk season files used by `fd_calib.py`.

## Weekly intake Dec 28 2026 (Edge Scout)

Scan: Kalshi public open markets excluding multivariate combos, 136,117 markets across 5,409 series (1,021 sports series), plus Dabble `competitions/active` (13 competitions: NFL, NBA, NHL, CFB, CBB, EPL, NBL, EuroLeague, Test Match cricket, PDC World Darts Championship, BBL, Cyclo Cross, T20 W). Candidate series not already on this list or on the leaderboard were calibrated with the packet method (`kalshi_calib.py`: settled markets, pregame candle ~6h before close, favourite side at ask + taker fee 0.07*a*(1-a), one leg per match).

| # | Market (Kalshi series) | Liquidity, Dec 28 ~5:25 AM PT | Retrospective lead (one leg per match, ask + taker fee) | Intake |
|---|---|---|---|---|
| 9 | **Women's T20 cricket match winner** (KXWT20MATCH) | 18 open markets / 9 events, volume 99,718, median spread 6.5c. Combo-eligible on the Dec 9 collection (9 events). Dabble lists T20 W. | Priced settled n=386 markets / 193 matches (Nov 8-Dec 28 2026). **Fav mid >= .70: n=49, 47 wins, hit .9592, mean exec .8418, all-in .8508, EV +10.84c, 95% CI [+4.73, +15.53]c.** .70-.80 n=15 EV +16.45c [+2.60, +24.53]; .80-.90 n=24 EV +9.55c [+0.98, +14.27]; >=.90 n=10 EV +5.51c [+4.39, +6.45]; >=.80 n=34 EV +8.36c [+2.15, +12.17]. Retrospective / post-hoc bucket screen, not OOS. | Added as leaderboard **E21**, status Idea |

Checked and not added (no retrospective lead with CI lower > 0 at a usable n, or liquidity too thin / spread too wide): KXNCAAFGAME, KXTESTMATCH, KXT20MATCH, KXODIMATCH, KXDARTSMATCH (fav >= .90 n=15 all won, but median T-6h spread 13c and broader buckets negative), KXCBAGAME, KXLIGAPORTUGALGAME, KXEGYPLGAME, KXENGNLGAME, KXSCOTTISHPREMGAME, KXSAUDIPLGAME, KXIDNSLGAME, KXEUROCUPGAME, KXEUROLEAGUEGAME, KXNBLGAME, KXAHLGAME, KXSIXKINGSMATCH, KXESOCCERGAME (1,500 settled, 0 priced at T-6h), KXEBASKETBALLGAME (priced n=2, spreads very wide).
