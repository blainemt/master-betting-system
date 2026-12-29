# All-Sport Kalshi Booster Universe + Combo Multiplier Mechanics (GB-145)

Snapshot: live Kalshi API via `research/live_snipe/kq.py`, pulled **Dec 26 2026, 5:00–5:03 PM PT**. RFQ experiments ran **5:06–5:19 PM PT**. Read-only: RFQs were created, quoted, and deleted. **Zero orders were placed or accepted.**

Raw data: `research/discovery/gb145_rfq_experiments/` (round-1 and round-2 RFQ results, analysis, specs, the experiment script, the per-series table, and examples).

## 1. What can go into a Kalshi combo right now

- The open cross-category collections are `KXMVECROSSCATEGORY-R`, `KXMVECROSSCATEGORY-SHARD1-R`, `KXMVESPORTSMULTIGAMEEXTENDED-R`, `KXMVECROSSCATEGORY-1MISS-R` (one leg may miss, i.e. Protected Picks) and `KXMVECROSSCATEGORY-2MISS-R`. All five list the **same 1,836 events across 187 series**.
- The collection is cross-category in name, but it also holds non-sports events: crypto, index, rates, FX, commodities, Rotten Tomatoes, GTA6 and Fed. Those are not betting legs and are left out of the counts below.
- **Eligible sports:** NBA, NHL, NFL, NCAAF, soccer (EPL, La Liga, Serie A, Ligue 1, EFL Championship, Scottish Prem, Belgian, A-League, Indonesian Liga), international basketball (EuroCup, EuroLeague, Japan B.League, BSL), darts, cricket (T20, WT20, WODI) and tennis (**ITF men only**, 2 eligible events).
- **Not eligible right now:** UFC/MMA, golf, esports, boxing, MLS and UCL/UEL. Their series exist on Kalshi but none of their events are in the combo collections. Tennis main tours (ATP/WTA) are not eligible either.
- **NCAAB/WCBB is eligible** (`KXNCAAMBGAME/SPREAD/TOTAL`, `KXNCAAWB*`), but it stays **excluded from Kalshi parlay recommendations** under Blaine's rule.
- **YES-only events** (the NO side cannot be a combo leg): `KXNBAGAME`, `KXNBA1H`, `KXNBA1Q`, `KXNBARACE`, `KXNCAAWBGAME`, darts, cricket, and international basketball moneylines. NHL, NFL, soccer, and NBA spreads/totals/props allow both sides.
- **No NHL `*PROT` series exists.** Protected player-prop series exist only for NBA (`KXNBAPTSPROT`, `REBPROT`, `ASTPROT`, `3PTPROT`, `PRAPROT`, `STLPROT`, `BLKPROT`, `STOCKPROT`, `2DPROT`, `3DPROT`) and NFL (`KXNFLPASSYDSPROT`, `PASSTDSPROT`, `PASSINTPROT`, `RECPROT`, `RECYDSPROT`, `RSHYDSPROT`, `RRYDSPROT`, `TDPROT`).

## 2. Booster-leg counts

Definition: one market side (YES or NO) whose ask is **80–98¢**, with displayed size of at least 5 contracts and a spread of 5¢ or less. NO sides on YES-only events are excluded. Counts are market-sides, so ladder rungs on the same game are counted separately. "D26" means the event ticker date is Dec 26.

### By sport

| Sport | D26 80%+ | D26 85%+ | D26 90%+ | D26 95%+ | D26 `*PROT` YES 80%+ | All open dates 80%+ / 90%+ |
|---|---|---|---|---|---|---|
| NBA | 1,127 | 892 | 634 | 324 | 76 (31 at 90%+) | 1,208 / 683 |
| NHL | 429 | 354 | 267 | 162 | 0 (no PROT series) | 494 / 282 |
| NFL (only WAS@MIN on Dec 26) | 253 | 199 | 144 | 76 | 21 (6 at 90%+) | 2,190 / 1,222 (Sunday slate) |
| NCAAF (2 bowls) | 65 | 49 | 31 | 17 | 0 | 153 / 83 |
| Soccer | 0 (no Dec 26 matches) | 0 | 0 | 0 | 0 | 292 / 156 (Dec 27–Jan 2) |
| Darts | 0 | 0 | 0 | 0 | 0 | 5 / 2 (Dec 27, YES-only) |
| Intl basketball | 2 | 0 | 0 | 0 | 0 | 5 / 2 |
| Cricket | 1 | 0 | 0 | 0 | 0 | 1 / 0 |
| Tennis (ITF) | 0 | 0 | 0 | 0 | 0 | 0 / 0 |
| NCAAB/WCBB (excluded by rule) | 0 | 0 | 0 | 0 | 0 | 58 / 39 |

### By series, Dec 26 (tight liquidity)

| Series | 80%+ | 85%+ | 90%+ | YES / NO | Examples |
|---|---|---|---|---|---|
| KXNHLTOTAL | 48 | 35 | 27 | 21 / 27 | NO Over 9.5: PIT@CAR 94¢, TB@FLA 97¢, UTA@LA 92¢, VGK@SJ 92¢, CBJ@WSH 92¢, NYI@BOS 85¢; YES Over 2.5 UTA@LA 98¢ |
| KXNHLGOAL | 138 | 115 | 90 | 0 / 138 | NO Ivar Stenberg 2+ goals 98¢, NO Parker Wotherspoon 1+ 98¢ |
| KXNHLPTS | 93 | 77 | 64 | 0 / 93 | NO Filip Hronek 3+ pts 98¢ |
| KXNHLAST | 69 | 56 | 46 | 0 / 69 | NO Kevin Fiala 2+ ast 98¢ |
| KXNHLSPREAD | 30 | 25 | 12 | 0 / 30 | NO TB wins by 1.5+ 98¢, NO MTL wins by 4.5+ 97¢ |
| KXNHLTEAMTOTAL | 21 | 16 | 6 | 7 / 14 | NO CBJ over 5.5 96¢ |
| KXNHLFIRSTGOAL | 18 | 18 | 18 | 0 / 18 | NO first goal Ivar Stenberg 98¢ |
| KXNHL1PSPREAD / 1PTOTAL | 6 / 4 | 6 / 4 | 4 / 0 | | NO SJ 1P by 1.5+ 93¢ |
| KXNBATOTAL | 74 | 59 | 43 | 31 / 43 | NO Over 235.5 TOR@ORL 98¢, NO Over 241.5 NOP@BKN 98¢, YES Over 192.5 MEM@LAC 97¢ |
| KXNBATOTALPRECISE | 64 | 51 | 39 | 29 / 35 | NO Over 251.5 MEM@LAC 98¢ |
| KXNBATEAMTOTAL | 97 | 79 | 55 | 43 / 54 | NO TOR over 123.5 98¢ |
| KXNBASPREAD | 69 | 59 | 47 | 0 / 69 | NO CHI wins by 24.5+ 98¢, NO MEM by 34.5+ 98¢ |
| KXNBA1HSPREAD / 1HTOTAL | 37 / 35 | 30 / 27 | 20 / 20 | | NO ORL 1H by 7.5+ 98¢; NO 1H Over 110.5 98¢ |
| KXNBA1QSPREAD / 1QTOTAL | 20 / 19 | 15 / 15 | 9 / 9 | | NO DAL 1Q by 13.5+ 95¢ |
| KXNBAREB / REBPROT | 102 / 49 | 85 / 42 | 64 / 33 | | NO Booker 8+ reb 98¢; PROT YES Claxton 2+ reb 98¢ |
| KXNBA3PT / 3PTPROT | 101 / 46 | 87 / 38 | 64 / 28 | | NO Max Christie 5+ 3PM 98¢; PROT YES D. Robinson 1+ 3PM 93¢ |
| KXNBAPTS / PTSPROT | 93 / 55 | 70 / 45 | 48 / 27 | | NO Naji Marshall 20+ 98¢; PROT YES N. Powell 10+ 94¢ |
| KXNBAAST / ASTPROT | 78 / 42 | 60 / 31 | 47 / 21 | | NO Poeltl 4+ ast 98¢; PROT YES Giddey 4+ ast 93¢ |
| KXNBAPRA / PRAPROT | 50 / 22 | 28 / 12 | 15 / 2 | | |
| KXNBASTL, BLK, STOCK, 2D, 3D (+PROT) | 23, 6, 4, 17, 3 | | | mostly NO | NO Ausar 3+ stocks-type ceilings |
| KXNFLSPREAD | 12 | 12 | 8 | 0 / 12 | NO WAS wins by 14.5+ 97¢, NO MIN by 23.5+ 90¢ |
| KXNFLTOTAL | 9 | 7 | 5 | 4 / 5 | NO Over 64.5 96¢, YES Over 22.5 96¢ |
| KXNFLTEAMTOTAL | 11 | 10 | 7 | 5 / 6 | YES MIN over 7.5 98¢ |
| KXNFLWINMARGIN | 4 | 3 | 3 | 0 / 4 | NO WAS by 15+ 97¢ |
| KXNFL1HSPREAD / 1QSPREAD | 9 / 5 | | | NO | |
| KXNFLTD / TDPROT | 19 / 11 | | | NO | NO Jefferson 3+ TD 98¢ |
| KXNFLRECYDS / RECYDSPROT | 40 / 11 | | | | PROT YES Jefferson 40+ rec yds 93¢ |
| KXNFLREC / RECPROT | 25 / 9 | | | | PROT YES Hockenson 2+ rec 95¢ |
| KXNFLRSHYDS | 24 | 18 | 15 | | NO Mason 100+ rush yds 98¢ |
| KXNCAAFSPREAD | 25 | 20 | 12 | 0 / 25 | NO Marshall by 20.5+ 98¢ |
| KXNCAAFTOTAL | 13 | 11 | 8 | 4 / 9 | NO Over 63.5 MINN@UCF 97¢ |

Soccer, next slates (all open dates, tight): KXEPLTOTAL 52 at 80%+ / 31 at 90%+ (NO Over 5.5 97¢, YES Over 0.5 96–98¢); KXEPLSPREAD 37 / 22 (NO underdog wins by 1.5+/2.5+ 97–98¢); KXLIGUE1SPREAD 14 / 9; KXSERIEASPREAD 14 / 9; KXEFLCHAMPIONSHIPTOTAL 37 / 23; KXEPL1HTOTAL 6 / 3 (NO 1H Over 3.5 96¢).

The NFL `*PRECISE` ladders (KXNFLPASSYDSPRECISE, KXNFLTOTALPRECISE) had **no** tight 80–98¢ sides. Their spreads are wide, so they are not usable boosters.

## 3. Live RFQ multiplier experiments

**Setup.** The base ticket was 4 `*PROT` YES legs from 4 different games: DETCHI Norman Powell 10+ pts, MEMLAC Cedric Coward 10+ pts, PHXDAL Cooper Flagg 4+ reb, and WASMIN T.J. Hockenson 2+ rec. Each variant added one leg, or three. Every RFQ was a $5 target-cost request. I waited 9 s, read the quotes, waited 3 s more, then deleted the RFQ. Round 1 ran 5:06–5:12 PM PT and round 2 ran 5:13–5:19 PM PT, with the base re-quoted between blocks. The buyer's YES price is 1 − no_bid, and the multiplier is 1 / YES price.

**Base quotes.** Best base multiplier: 1.307x (R1 start), 1.350x (R1 end), 1.335x, 1.307x, 1.312x, 1.282x (R2 bases). The base legs' own asks drifted during the session. For example, Powell moved from 94¢ to 99¢. So each variant is compared with the base interpolated in time, and also with its own **posted** multiplier (the product of the leg asks).

### Marginal effect of adding one leg (best quote)

| Added leg | Ask | Best mult | Marginal mult ratio | Naive 1/ask | Credit (marginal ÷ naive) | Best maker |
|---|---|---|---|---|---|---|
| NHL PIT@CAR NO Over 9.5 (R1) | 94¢ | 1.391x | 1.062 | 1.064 | 99.9% | 3bfc7aa4 |
| NHL CBJ@WSH NO Over 9.5 (R1) | 92¢ | 1.420x | 1.080 | 1.087 | 99.3% | 3bfc7aa4 |
| NHL VGK@SJ NO Over 9.5 (R1) | 92¢ | 1.420x | 1.078 | 1.087 | 99.2% | 3bfc7aa4 |
| NHL TB@FLA NO Over 9.5 (R1) | 99¢ | 1.321x | 1.007 | 1.010 | 99.7% | 3bfc7aa4 |
| NHL NYI@BOS NO Over 9.5 (R1) | 85¢ | 1.558x | 1.186 | 1.176 | 100.8% | 91e827a3 |
| NHL UTA@LA YES Over 2.5 (R1) | 98¢ | 1.333x | 1.011 | 1.020 | 99.0% | 3bfc7aa4 |
| NCAAF MINN NO wins by 17.5+ (R1) | 94¢ | 1.420x | 1.075 | 1.064 | 101.0% | 3bfc7aa4 |
| EPL Coventry NO wins by 2.5+ (R1) | 98¢ | 1.362x | 1.029 | 1.020 | 100.9% | 3bfc7aa4 |
| EPL Crystal Palace NO wins by 1.5+ (R1) | 97¢ | 1.376x | 1.038 | 1.031 | 100.6% | 3bfc7aa4 |
| NBA NOP@BKN NO Over 241.5, other NBA game (R1) | 98¢ | 1.350x | 1.016 | 1.020 | 99.6% | 3bfc7aa4 |
| NBA TOR@ORL NO Over 235.5, other NBA game (R1) | 99¢ | 1.350x | 1.015 | 1.010 | 100.5% | 3bfc7aa4 |
| NBA NOP NO wins by 11.5+ (R1) | 100¢ | 1.259x | 0.945 | 1.000 | 94.5% | 6105863f (3bfc7aa4 did not quote) |
| Same game: DETCHI Ausar Thompson 4+ reb `*PROT` YES (R1 / R2) | 93¢ / 91¢ | 1.350x / 1.395x | 1.012 / 1.048 | 1.075 / 1.099 | 94.1% / 95.4% | 3bfc7aa4 / 0cb887a8 |
| Same game: DETCHI Nic Claxton 2+ reb `*PROT` YES (R1 / R2) | 99¢ | 1.359x / 1.186x | 1.017 / 0.894 | 1.010 | 100.7% / 88.5% | 91e827a3 / 6105863f (3bfc7aa4 absent both times) |
| Same game: DETCHI NO CHI wins by 24.5+ (R1 / R2) | 98¢ | 1.319x / 1.280x | 0.986 / 0.968 | 1.020 | 96.6% / 94.9% | 3bfc7aa4 |
| Same game: DETCHI Tre Jones NO 20+ pts (R1 / R2) | 96¢ | 1.043x / 1.292x | 0.778 / 0.979 | 1.042 | 74.7% / 94.0% | 1768041e / 3bfc7aa4 |
| Same game: DETCHI NO Over 254.5 (R1 / R2) | 96¢ | 1.341x / 1.279x | 0.998 / 0.972 | 1.042 | 95.8% / 93.4% | 6105863f / 3bfc7aa4 |
| Same game: DETCHI Jenkins 1+ 3PM `*PROT` YES (R1 / R2) | 88¢ / 85¢ | 1.408x / 1.443x | 1.047 / 1.101 | 1.136 / 1.176 | 92.1% / 93.5% | 6105863f / 3bfc7aa4 |
| 3× NHL NO Over 9.5 (R1) | 96¢, 100¢, 91¢ | 1.553x | 1.153 | 1.145 | 100.7% | 91e827a3 |
| 3× NHL NO Over 9.5 (R2) | 98¢, 78¢, 92¢ | 1.845x | 1.417 | 1.422 | 99.6% | 91e827a3 |
| NHL PITCAR NO 9.5 + EPL Coventry NO 2.5+ (R2) | 98¢, 98¢ | 1.319x | 1.021 | 1.041 | 98.1% | 3bfc7aa4 |

"Credit" is the share of the added leg's standalone odds multiplier that the combo quote actually paid. 100% means no haircut.

### Findings

1. **Independent legs are paid at essentially full standalone odds.** Cross-sport legs (NHL totals, NCAAF spread, EPL spread) and legs from other NBA games got **99–101%** of 1/ask from the best quote in round 1. Three NHL NO Over 9.5 legs stacked together got 100.7% (R1) and 99.6% (R2). Blaine's observation holds: an independent 92¢ leg adds about +8.7% to the payout, a 94¢ leg about +6%, a 97¢ leg about +3%, and a 99¢ leg about +1%.
2. **Same-game legs are haircut, and sometimes the payout goes down.** Adding a leg from a game already on the ticket returned only **92–96%** of its standalone multiplier, whether it was a `*PROT` YES floor or an unprotected NO. Two same-game additions made the best quote *worse* than the base: Claxton 2+ reb `*PROT` YES at 99¢ in R2 gave 0.894x, and the CHI spread NO in R2 gave 0.968x. The likely cause is correlation pricing plus the best maker declining to quote.
3. **A 99–100¢ leg can cost payout if it drives away the best maker.** NOP spread NO at 100¢: maker 3bfc7aa4 did not quote, and the best remaining quote was 1.259x versus a base of about 1.31x. Same-game Claxton 99¢: 3bfc7aa4 was absent in both rounds. Before adding a near-certain leg, check that the best maker still quotes.
4. **Maker behavior differs a lot.**
   - **3bfc7aa4** was the best or near-best quote on almost every ticket and passed independent legs through at full value.
   - **91e827a3** showed up mainly when NHL legs were added and was best on the 85¢ NYI@BOS leg and on both 3× NHL stacks.
   - **6105863f** quoted **exactly 1.255x** on the base and on every NHL-addition ticket in R1, giving those added legs zero credit.
   - **1768041e** quoted 1.03–1.25x throughout, and **1a8d2a90** quoted a 1.001x placeholder.
   - Takeaway: always read all quotes and take the best. Never assume the posted product.
5. **Tick rounding.** Every no_bid in the sample sat on a **0.1¢ grid** (0.2350, 0.2810, …), even though the collection allows 0.01¢ steps at the price edges. At a base price of about 0.75, one tick is about 0.13% of the multiplier, so there is no meaningful free rounding cliff at these prices. Rounding could matter for very long parlays whose YES price is near 0.001–0.01. That was not tested here.
6. **Caveats.** This is one base ticket, one evening, with 1–2 observations per leg type. Base-leg asks drifted by up to 5¢ during the session. Treat the percentages as directional until the queued studies repeat them across many bases and slates.

### Practical rule from the experiments

- Stack **independent** 85–99¢ legs: other sports, or other games in the same sport. They add close to their full odds multiplier.
- Avoid adding legs from a game already on the ticket just to raise the payout. They return about 92–96% of face value and can lower the best quote.
- Re-quote after each addition and confirm the best maker is still present, especially for 99–100¢ legs.
- Keep `*PROT` on every YES player prop. Protected Picks stays on for every Kalshi parlay.

## 4. Blueprint: all-sport booster engine

1. **Independent tail totals and alt spreads.** NHL NO Over 9.5/10.5 and YES Over 2.5; NBA NO extreme totals and spreads, plus team totals; NFL/NCAAF NO extreme totals and spreads, and team-total floors; soccer NO Over 5.5, NO Over 3.5 in the 1st half, and NO on underdog +1.5/+2.5; darts YES-only favorites. Veto filters by sport:
   - NHL: starting goalies, xG, referees, empty-net and overtime risk.
   - NBA: pace and defensive rating.
   - NFL: wind and weather.
   - Soccer: xG.
   - MLB (2027): park factors.
2. **Role-locked structural NO ceilings.** Assists NO on non-passing bigs, rebounds NO on perimeter guards, 3PM NO on non-shooters, NHL goals/points/assists NO on depth players, and NFL yardage NO. An injury or blowout benching helps these NO legs.
3. **Live cushion scanner.** Look at live games for legs whose real probability is 97%+ and that still add payout.
4. **RFQ haircut map.** Measure marginal payout lift ÷ marginal loss probability for every series, and track which maker quotes best.
5. **Game-script stacking.** Only use it when the correlation is *positive* and the quote still pays. Same-game legs were haircut in these experiments.
6. **Integration.** `*PROT` stays mandatory on all YES player props. Add vetted independent team-level and structural NO boosters. Never use NCAAB. Dabble slips stay at exactly 16 legs.

Queued research: Claude Architect **CLA-072** (priority 0, multiplier reverse-engineering), **CLA-073..078** (the six booster briefs), and Freebuff **FBQ-821**.

## 5. Status at 5:23 PM PT

- CLA-072 (priority 0) was picked up by the Claude drain loop at 5:22 PM PT. CLA-073 through CLA-078 were picked up by parallel workers 5, 2, 3, 4, 7 and 8 at 5:23 PM PT.
- Freebuff job `queue/00_FBQ-821_kalshi_combo_multiplier_near_guaranteed_legs.txt` was dropped with the `00_` priority prefix. It was still waiting for a free Freebuff slot at 5:23 PM PT.
