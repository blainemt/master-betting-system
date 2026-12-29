# Kalshi postmortem and parlay-improvement research · 2026-10-21

As of 7:48 PM PT, Oct 21. All Kalshi calls were read-only GETs (fills, settlements, positions, balance, markets). No orders were placed and no quotes were accepted.
Box scores come from ESPN through the recorder robots/backoff client.

To reproduce:
- `python3 research/kalshi_postmortem/postmortem.py` (live re-pull)
- `python3 research/kalshi_postmortem/history.py`
- `python3 -m research.kalshi_postmortem.analyze`
- `python3 research/kalshi_postmortem/payout_table.py`

Frozen tests are in PREREG.md and the numbers are in results.json, history.json and payout_table.json. Leg-level tables are in leg_tables.md and postmortem.json. Raw API pulls are in raw/ and are not committed.

## 1. What killed each combo

**Status key**
- **hit / miss:** Kalshi settled the leg.
- **hit\*:** the box score already reached the strike, but Kalshi hasn't settled the leg.
- **miss\*:** the game is final and the stat is under the strike, but Kalshi hasn't settled the leg.
- **open:** the game is still in progress.

### Combo 1: 43 legs, 4,166.66 YES at $0.0011, $4.90 including fees
Kalshi **finalized it NO**. The leg tally: 30 hit, 2 missed, 11 open.

**The two misses, both on one player (Jeremiah Fears, NOP, 3 legs in the combo):**
- **Fears 15+ points:** he scored 8 in 21 minutes against about 26 expected, with 3 fouls. The game was close (final margin 3), so this was not a blowout.
  - Kalshi priced this leg at **30¢**. Our Model % was **71.7%**, the biggest disagreement between model and price in the combo.
  - The ≤94¢ cap only limits expensive legs, so it let a 30¢ leg in.
- **Fears 2+ assists:** he had 1 assist in 21 minutes, in the same close game. Our Model % was 79.1% against a 77¢ price. This was an ordinary miss.

**Also failing or at risk when the combo died:**
- **Tari Eason 2+ rebounds:** 1 rebound in 3 minutes, a coach's decision, with HOU up 19. This one really is blowout or bench minutes. He was a non-core leg: he started 1 of his last 5 games.
- **8 PHX@POR legs:** POR led by 29 early.

**The structural problem**
- **Our own model said the combo was worth 1% of its price.** In 36 of 43 legs, Model % was below Kalshi's price: on average 76.3% vs 84.6¢. The product of Model % across all legs was 1.1e-5, against a quote of 1.1e-3.
- **We paid well above the legs' combined price.** The RFQ quote was 2.46× the product of the leg asks (4.5e-4). That cut the payout from about $10.2k to $4.17k on the same stake.

### Combo 2: 14 legs, 2,000 YES at $0.0013, $2.78 including fees
Still open (all 14 legs).

**What is going wrong**
- **Too many legs in one game, and it's a blowout.** 8 of 14 legs are in PHX@POR, which had a 29-point margin by the first half.
  - Holiday has 4 legs and Booker has 2. Same-player legs move together, so this is all-or-nothing on two players in a blowout.
- **Bench players.** Brook Lopez (2 legs) and Precious Achiuwa were **not in the confirmed starting five**. RotoWire posted it at 7:16 PM PT, before the 7:22 PM placement.
  - Neither had entered the game in the 1st quarter.
  - The new core rule (below) flags all three legs.
- **11 legs were placed in-game,** so their pregame Model % is stale.
- **RFQ markup: 1.30×** the product of the leg asks.

### Blaine's full Kalshi history (126 combos since Aug 15)
- **Spend:** $473.89 on YES buys plus $37.00 in fees.
- **Wins:** none settled as a paid win. The only combo that settled YES had been sold early at 69¢. Three early sells recovered about $81.
- **This record is what the prices predicted.** At fill prices the expected number of wins was **1.0**, and the chance of zero wins was 36%. So the record is consistent with the prices, and it shows no edge.
- **Most losses weren't close.** Median 12 legs and median 5 misses per losing combo. Only 3 of 116 lost by one leg, and 7 by two.

## 2. Diagnosis

| Question | Answer |
|---|---|
| Blowout bench minutes | 0 of 2 settled misses. Eason (bench, HOU +19) is the one real case so far, and combo 2's 8 PHX@POR legs are at risk. Pregame blowout proxy H5 was **not significant** (+0.55 pp, CI [−0.16, +1.26]). The existing exclusion for high blowout risk stays. |
| Model overconfident on low strikes | **No, the opposite.** H2: on 51,073 NBA low-strike legs, our raw NegBin tail is *under*-confident by **+2.7 pp** (CI [2.3, 3.0]) across threes, rebounds, assists and points, all passing FDR. The problem was not that our model was too high. Kalshi's low-strike prices sat *above* our Model % on 36 of 43 legs, and we bought them anyway. |
| Correlated legs | Combo 1 had 8 players with 2–3 legs each, and both misses were the same player. Combo 2 put 57% of its legs in one game and 4 legs on Holiday. In parlays R1, same-player different-stat legs correlate at +0.26 (NBA), NBA teammates in the same market at −0.04, and cross-game legs at about 0. |
| RFQ markup | 2.46× on 43 legs and 1.30× on 14 legs, about **2% per leg** compounding, plus a **7% fee** on cost for both combos. |
| Do the caps and the Model % sort push us into bad legs? | **Yes.** The ≤94¢/≤90¢ cap bounds price from above only, so a 30¢ leg got in. Sorting by Model % ignores price, so it picks legs where Kalshi's price is higher than our own number. Model % is the right *display* sort, but parlay selection needs a price check. |

## 3. Pre-registered tests (BH q = .10, one family of 10)

| Test | Result | FDR |
|---|---|---|
| H1 MAIN near-lock [.90,.95) pooled: hit − price | +4.1 pp, CI [−0.7, +7.6], n = 89 | fail |
| H1 MAIN [.95,.99) | fewer than 30 legs, untestable | – |
| H1 ALT D-MKT [.95,.99), secondary | +0.8 pp. Known artifact: our derived tails run wide | descriptive |
| H2 NBA low strikes, raw model | +2.7 pp, underconfident (threes +2.0, rebounds +2.4, assists +2.7, points +4.0) | **pass** (5) |
| H3 starter (≥ 80% of last 5) and not on a back-to-back, vs the rest | **+2.0 pp** relative, CI [1.3, 2.7] (+3.5 vs +1.5) | **pass** → shipped |
| H4 model ≥ price + 10 pp: Brier(model) − Brier(price) | +0.006, CI [−0.008, +0.021], n = 636 | fail: no evidence either side wins |
| H5 blowout proxy (top 20% strength gap) vs the rest | +0.55 pp | fail |

**Ideas tested without the cached data they need, so no verdict:**

| Idea | Status |
|---|---|
| Live sniping | Pre-registered for forward logging. Tonight's snipe log belongs to the other worker and I didn't touch it. |
| Shopping RFQ makers and timing quotes | Needs at least 30 logged RFQs that record every quote. Start logging all quotes per RFQ. |
| Most-liquid markets | Needs historical leg asks at quote time. |
| Ladder / rolling winnings | Same hit rate as a parlay with the same legs. A ladder of singles pays about 0.07×(1 − price) in fees per step instead of about 2% per leg in RFQ markup. That's cheaper only at 90¢+ prices, and it needs games that run in sequence. |
| Positive correlation stacking | Makers likely price it in (unverified). It raises variance more than the hit rate. |

## 4. Best achievable hit rate vs payout (measured costs, prices assumed fair)

| Payout | Fair 1/X | Best realistic | How |
|---|---:|---:|---|
| 2× | 50% | **48.3%** | single leg at about 48¢ (a ladder of 97¢ singles gets 46.7%) |
| 5× | 20% | **18.9%** | single at about 19¢ |
| 10× | 10% | **9.4%** | single at about 9¢ |
| 100× | 1% | **0.78%** | 7 legs at 50¢ (14 legs at 70¢: 0.68%; 33 legs at 85¢: 0.47%) |
| 1000× | 0.1% | **0.06%** | about 11–21 legs at 50–70¢. 49 legs at 85¢: 0.035%; 222 legs at 95¢: 0.001% |

**What the table means**
- **Near-lock legs don't work in RFQ combos.** With about 2% markup per leg, 95¢ legs are the *worst* way to build big payouts.
- **50/50 is roughly the ceiling at 2×.** A 100% hit rate doesn't exist.
- **Only a real edge per leg helps.** Hit rates beat 1/X only if each leg is underpriced by more than the roughly 2% markup. Our best measured effect is H3's +2 pp, and that's measured against our model, not against Kalshi's price.
- **The optimistic case is unproven.** If 97¢ legs truly hit 98.5%, a 2× ladder of 97¢ singles would hit 68.5%. Nothing we have measured shows that.

## 5. Shipped (defaults)
- `engine/parlay_rules.py`, which marks each NBA player leg as **core** or not.
  - A core leg's player started at least 80% of his last 5 games, or is in the latest confirmed RotoWire starting five posted before the leg was shown.
  - His team also must not have played the previous PT day.
  - A player missing from a confirmed starting five is bench.
- Alt 50 rows now carry `core`, `starter_rate`, `pregame_starter`, `b2b`, plus the flags "Core: starter, rested" and "Bench or back-to-back; parlay excluded".
- `alt50.parlay()` now **excludes `core is False` legs by default**; `core_only=False` overrides it. Unknown core status is allowed.
  - It also returns `est_quote`, `est_payout` and `est_markup` (1.02 per leg plus 7% fee) and `model_ev_per_dollar`, so the RFQ cost is visible before requesting a quote.
- On tonight's combos, this rule would have dropped Eason, Queen, Sheppard, Mamukelashvili, Mathurin and Gillespie from combo 1, and Lopez ×2 and Achiuwa from combo 2.
- Tests: `tests/test_parlay_rules.py` and the updated `tests/test_alt50.py`.

**Recommended, not shipped (not validated on graded Kalshi results yet)**
- For parlays, require Model % ≥ Kalshi price.
- Cap legs per game at 3 and legs per player at 1–2.
- Cap total legs at 10–15 for $1k+ payouts.
- Log every RFQ quote, so maker shopping can be tested.
## Combo 1 legs

| Leg | Model % | Price | Status | Actual / strike | Min / exp | PF | Game margin | Core |
|---|---:|---:|---|---|---|---:|---:|---|
| Jabari Smith Jr. 2+ Rebounds | 90.7 | 91¢ | hit* | 3.0 / 2 | 32.0 / 36.0 | 3.0 | 19 (In Progress) | yes |
| Tari Eason 2+ Rebounds | 87.8 | 94¢ | open | 1.0 / 2 | 3.0 / 24.4 | 1.0 | 19 (In Progress) | NO |
| Isaiah Collier 2+ Assists | 88.1 | 89¢ | hit* | 3.0 / 2 | 16.0 / 30.2 | 0.0 | 20 (Final) | yes |
| Derik Queen 4+ Rebounds | 87.1 | 75¢ | hit | 10.0 / 4 | 18.0 / 22.9 | 3.0 | 3 (Final) | NO |
| Jarace Walker 2+ Rebounds | 85.8 | 90¢ | hit | 6.0 / 2 | 19.0 / 29.9 | 2.0 | 3 (Final) | yes |
| Toumani Camara 1+ Threes | 81.7 | 87¢ | open | 0.0 / 1 | 6.0 / 32.8 | 2.0 | 29 (In Progress) | yes |
| Reed Sheppard 1+ Threes | 82.1 | 81¢ | hit* | 1.0 / 1 | 14.0 / 27.8 | 1.0 | 19 (In Progress) | NO |
| Jrue Holiday 1+ Threes | 79.1 | 83¢ | open | 0.0 / 1 | 7.0 / 30.8 | 0.0 | 29 (In Progress) | yes |
| Kevin Durant 2+ Assists | 78.6 | 92¢ | hit* | 3.0 / 2 | 34.0 / 35.7 | 2.0 | 19 (In Progress) | yes |
| Ty Jerome 1+ Threes | 79.2 | 93¢ | hit | 5.0 / 1 | 32.0 / 22.6 | 4.0 | 20 (Final) | yes |
| Jeremiah Fears 2+ Assists | 79.1 | 77¢ | miss* | 1.0 / 2 | 21.0 / 26.1 | 3.0 | 3 (Final) | yes |
| Jeremiah Fears 2+ Rebounds | 78.7 | 75¢ | hit* | 3.0 / 2 | 21.0 / 26.1 | 3.0 | 3 (Final) | yes |
| Kelly Oubre Jr. 2+ Rebounds | 79.2 | 93¢ | hit* | 2.0 / 2 | 28.0 / 29.8 | 3.0 | 3 (Final) | yes |
| Saddiq Bey 2+ Rebounds | 77.7 | 86¢ | hit | 5.0 / 2 | 24.0 / 32.9 | 1.0 | 3 (Final) | yes |
| Ace Bailey 2+ Rebounds | 77.9 | 88¢ | hit | 5.0 / 2 | 24.0 / 30.4 | 3.0 | 20 (Final) | yes |
| Jrue Holiday 2+ Assists | 77.4 | 92¢ | open | 1.0 / 2 | 7.0 / 30.8 | 0.0 | 29 (In Progress) | yes |
| Sandro Mamukelashvili 2+ Rebounds | 76.9 | 93¢ | hit* | 2.0 / 2 | 6.0 / 21.3 | 0.0 | 1 (In Progress) | NO |
| Amen Thompson 4+ Rebounds | 77.0 | 94¢ | hit | 7.0 / 4 | 29.0 / 38.4 | 1.0 | 19 (In Progress) | yes |
| Jerami Grant 1+ Threes | 77.2 | 74¢ | hit* | 2.0 / 1 | 24.0 / 30.9 | 2.0 | 20 (Final) | yes |
| Jrue Holiday 2+ Rebounds | 75.9 | 92¢ | open | 1.0 / 2 | 7.0 / 30.8 | 0.0 | 29 (In Progress) | yes |
| Kevin Durant 1+ Threes | 75.7 | 88¢ | hit* | 1.0 / 1 | 34.0 / 35.7 | 2.0 | 19 (In Progress) | yes |
| Saddiq Bey 1+ Threes | 75.7 | 70¢ | hit* | 2.0 / 1 | 24.0 / 32.9 | 1.0 | 3 (Final) | yes |
| Andrew Nembhard 4+ Assists | 76.1 | 81¢ | hit | 9.0 / 4 | 34.0 / 30.1 | 4.0 | 3 (Final) | yes |
| Bennedict Mathurin 2+ Rebounds | 75.8 | 82¢ | hit* | 3.0 / 2 | 18.0 / 27.0 | 3.0 | 3 (Final) | NO |
| Al Horford 2+ Rebounds | 75.0 | 91¢ | open | 0.0 / 2 | 6.0 / 24.4 | 0.0 | 1 (In Progress) | yes |
| Jabari Smith Jr. 1+ Threes | 75.5 | 85¢ | hit | 3.0 / 1 | 32.0 / 36.0 | 3.0 | 19 (In Progress) | yes |
| Tyrese Haliburton 1+ Threes | 75.2 | 93¢ | hit* | 2.0 / 1 | 34.0 / 32.5 | 0.0 | 3 (Final) | yes |
| Ja Morant 4+ Assists | 73.5 | 77¢ | open | 3.0 / 4 | 8.0 / 28.4 | 0.0 | 29 (In Progress) | yes |
| Ace Bailey 1+ Threes | 74.3 | 75¢ | hit* | 2.0 / 1 | 24.0 / 30.4 | 3.0 | 20 (Final) | yes |
| Toumani Camara 2+ Rebounds | 72.9 | 94¢ | hit* | 2.0 / 2 | 6.0 / 32.8 | 2.0 | 29 (In Progress) | yes |
| Zach Edey 6+ Rebounds | 72.9 | 89¢ | hit | 9.0 / 6 | 21.0 / 26.2 | 3.0 | 20 (Final) | yes |
| Devin Booker 1+ Threes | 72.5 | 84¢ | open | 0.0 / 1 | 10.0 / 34.0 | 1.0 | 29 (In Progress) | yes |
| Luka Doncic 2+ Threes | 71.8 | 88¢ | hit* | 3.0 / 2 | 12.0 / 36.4 | 1.0 | 1 (In Progress) | yes |
| Jeremiah Fears 15+ Points | 71.7 | 30¢ | miss | 8.0 / 15 | 21.0 / 26.1 | 3.0 | 3 (Final) | yes |
| Collin Gillespie 1+ Threes | 71.1 | 88¢ | open | 0.0 / 1 | 8.0 / 27.8 | 2.0 | 29 (In Progress) | NO |
| Fred VanVleet 1+ Threes | 70.9 | 90¢ | hit* | 2.0 / 1 | 26.0 / 34.0 | 4.0 | 19 (In Progress) | yes |
| Max Christie 1+ Threes | 69.5 | 84¢ | hit* | 1.0 / 1 | 24.0 / 27.5 | 1.0 | 19 (In Progress) | yes |
| Keyonte George 1+ Threes | 70.0 | 86¢ | hit | 4.0 / 1 | 29.0 / 30.8 | 4.0 | 20 (Final) | yes |
| Jaylen Wells 1+ Threes | 69.8 | 82¢ | hit* | 1.0 / 1 | 28.0 / 25.1 | 3.0 | 20 (Final) | yes |
| Jalen Green 1+ Threes | 68.5 | 87¢ | open | 0.0 / 1 | 8.0 / 29.4 | 1.0 | 29 (In Progress) | yes |
| Austin Reaves 2+ Rebounds | 68.5 | 93¢ | open | 0.0 / 2 | 9.0 / 36.2 | 0.0 | 1 (In Progress) | yes |
| Naji Marshall 2+ Rebounds | 69.2 | 87¢ | hit* | 2.0 / 2 | 22.0 / 29.2 | 2.0 | 19 (In Progress) | yes |
| Jarace Walker 1+ Threes | 68.9 | 75¢ | hit* | 1.0 / 1 | 19.0 / 29.9 | 2.0 | 3 (Final) | yes |

## Combo 2 legs

| Leg | Model % | Price | Status | Actual / strike | Min / exp | PF | Game margin | Core |
|---|---:|---:|---|---|---|---:|---:|---|
| Toumani Camara 1+ Threes | 81.7 | 86¢ | open | 0.0 / 1 | 6.0 / 32.8 | 2.0 | 29 (In Progress) | yes |
| Brook Lopez 1+ Threes | 62.8 | 71¢ | open | – / 1 | – / 26.8 | – | 5 (In Progress) | NO |
| Al Horford 2+ Assists | 58.0 | 66¢ | open | 1.0 / 2 | 6.0 / 24.4 | 0.0 | 1 (In Progress) | yes |
| Precious Achiuwa 6+ Rebounds | 57.7 | 56¢ | open | – / 6 | – / 31.1 | – | 5 (In Progress) | NO |
| Draymond Green 1+ Threes | 57.4 | 67¢ | open | 0.0 / 1 | 8.0 / 29.5 | 1.0 | 1 (In Progress) | yes |
| Ja Morant 6+ Assists | 57.3 | 53¢ | open | 3.0 / 6 | 8.0 / 28.4 | 0.0 | 29 (In Progress) | yes |
| Al Horford 4+ Rebounds | 57.2 | 63¢ | open | 0.0 / 4 | 6.0 / 24.4 | 0.0 | 1 (In Progress) | yes |
| Jrue Holiday 2+ Threes | 56.6 | 57¢ | open | 0.0 / 2 | 7.0 / 30.8 | 0.0 | 29 (In Progress) | yes |
| Jrue Holiday 4+ Rebounds | 56.3 | 56¢ | open | 1.0 / 4 | 7.0 / 30.8 | 0.0 | 29 (In Progress) | yes |
| Brook Lopez 4+ Rebounds | 56.3 | 58¢ | open | – / 4 | – / 26.8 | – | 5 (In Progress) | NO |
| Jrue Holiday 4+ Assists | 55.9 | 52¢ | open | 1.0 / 4 | 7.0 / 30.8 | 0.0 | 29 (In Progress) | yes |
| Jrue Holiday 10+ Points | 55.5 | 68¢ | open | 4.0 / 10 | 7.0 / 30.8 | 0.0 | 29 (In Progress) | yes |
| Devin Booker 2+ Threes | 55.3 | 55¢ | open | 0.0 / 2 | 10.0 / 34.0 | 1.0 | 29 (In Progress) | yes |
| Devin Booker 4+ Rebounds | 55.1 | 55¢ | open | 0.0 / 4 | 10.0 / 34.0 | 1.0 | 29 (In Progress) | yes |
