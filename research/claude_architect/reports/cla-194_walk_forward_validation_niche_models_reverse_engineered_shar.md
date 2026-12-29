# CLA-194 — Walk-Forward Validation: Niche Models & Reverse-Engineered Sharp Accounts

**Author:** Claude Architect (Worker 8) · **Date:** 2026-12-27 · **Status:** research only; no production code, bets, RFQs or databases touched
**Reference:** `research/discovery/external_models_gap_audit_2026-12-23.md`, section "Niche Models & Reverse-Engineered Sharp Accounts" (lines 45–62) and queue item EXT-003 (line 67)
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only

---

## 1. Verdict

**REJECT for promotion.** None of the trading recipes reverse-engineered from the sharp accounts improves the realized hit rate or calibration of 90%+ legs, protected floors, NO ceilings or tail-total and spread boosters on our own data. The fresh Kalshi mid stays the probability of record. Three flags go to a shadow log; nothing changes in the placer or the gates.

| # | Recipe from the audit section | What our data shows | Verdict |
|---|---|---|---|
| 1 | Buy only in the 50–70c band ("88M" wallet: +15.2% return at 50–60c, +31.1% at 60–70c) | 2,533 tracked legs at 50–70c hit 62.3% against a 62.7c ask: −0.4 pp (SE 1.1). At 60–70c the claimed return is 18 standard errors above ours. A walk-forward band shift does not beat the mid. | **Reject** |
| 1b | Never buy below 30c | Confirmed, and already our practice (18 of 7,676 placed legs). Takers on the cheap side of our legs lost 7% to 32% of stake. The loss is the spread, not a mispriced mid. | No change needed |
| 2 | Probe with a small taker order, then rest maker orders at better prices | Resting one tick above the first bid fills 29% of 90c+ legs and saves 1.7c, but the filled legs hit **91.4% against 93.2%** for the unfilled ones (−1.84 pp, SE 0.76). The legs you get are the ones the market marked down. | **Reject** for leg accuracy; telemetry flag |
| 3 | Buy when devigged sportsbook fair exceeds the prediction-market price by 3+ points ("Swisstony") | On 12,145 NCAAB legs with a DraftKings line, legs flagged at 3+ points hit 70.0% against a 71.0c ask and a 77.0% book fair. The book-derived fair has a worse Brier score than the Kalshi mid, and its walk-forward blend weight is about 0.05. | **Reject** as a selector; one shadow flag |
| 4 | Be the NO maker against YES-biased flow at the tail | No stable NO-over-YES gap at 90c+: the sign flips between the 90–95c and 95c+ bands in both NBA and pooled data. | **Reject** as a leg tilt |
| 5 | Conviction-weighted sizing, fractional Kelly | Our largest 5% of tickets ($273.97 of $1,030.16) won 0 of 15 and had the lowest leg hit rate (73.3% against 81.5%). Nothing to promote. | **Reject** |
| 6 | Niche repositories (isotonic + EV, CLV tracking, shadow-fill replay, five-gate risk) | Tested in sibling brief CLA-196 and rejected for probability and selection use; not repeated here. | No change |
| — | Read-across to Dabble: rank legs by model probability minus Dabble-implied probability | The 86 legs with a 3+ point model "edge" hit 51.2% against 71.5% for the rest. | **Reject**; shadow flag |

One result is worth carrying forward as a warning rather than a rule: **a falling ask is bad news about the leg, and the latest mid already contains it.** Buying cheaper by waiting is not free accuracy.

---

## 2. What the topic is

The topic is a real section of the Dec 23 external-models audit, not a status heading. It contains:

- **Three reverse-engineered trader profiles.** The "88M" Polymarket wallet (a tennis and soccer specialist), "Swisstony" (Polymarket sports) and the aggregate Kalshi flow studies by Becker and CEPR.
- **A list of open repositories**, each marked in the audit itself as already covered by our tooling.
- **Candidate X handles** for a watch list.

The profiles trade sports outside our scope (tennis, soccer), so I did not test their picks. I tested their **mechanics** on our six sports, because the mechanics are what EXT-003 proposes to copy:

| Mechanic | Testable claim |
|---|---|
| Entry band | Legs priced 50–70c beat their price; legs under 30c lose |
| Probe then rest | Resting orders after a probe buy the same legs cheaper |
| Book-versus-market gap | Sportsbook fair minus market price above 3 points marks winners |
| Maker NO against YES flow | NO at the tail beats YES at the same price |
| Conviction sizing | Concentrating stake on a few tickets pays |

EXT-003 never produced a study. `research/freebuff_runs/queue/queue.json` still shows it as `launched`, but `research/freebuff_runs/logs/EXT-003_reverse_engineered_sharp.status.json` records the session as `closed_by_daemon` on Dec 23 with "no child work; last study write never". The CLA briefs are therefore the first scored tests of that item on real Kalshi quotes.

The brief asks whether the topic improves **leg hit rate and calibration**. Three of the five mechanics are about execution price. I scored each on both: what it does to the price paid, and what it does to the hit rate of the legs you end up holding.

### 2.1 Sibling briefs on the same section

The brief generator makes one brief per heading, so this parent heading and its two sub-headings each got one. Both siblings finished while this run was in progress, on different extracts:

- **CLA-195** ("Reverse-engineered top traders") tested the entry band, the under-30c exclusion, the NO tilt, the 3-point book gap and conviction stakes. It judged probe-then-maker **not testable from disk**, because no combo was quoted twice at different times, and reported maker results only as upper bounds that assume random fills.
- **CLA-196** ("Niche open models / repos") tested the repository recipes (isotonic plus EV selection, category auto-block, CLV as a signal, half-Kelly) and rejected all of them for probability or selection use.

Cross-check of the shared results:

| Result | CLA-195 | This report |
|---|---|---|
| 50–70c tracked legs against the ask | 2,513 legs, −0.3 pp | 2,533 legs, −0.4 pp (SE 1.1) |
| Cheap side of our legs | Takers lose in every band under 30c; no bias at the mid | Takers lose 7% to 32%; 0.2 to 0.4 pp short of the mid |
| Book minus ask of 3+ pp, NCAAB | 402 of 11,868 legs; 8–9 pp under the book's claim | 373 of 12,145 legs; 7.0 pp under the book's claim |
| Kalshi mid against the DraftKings close | Mid better on moneyline and spread, level on totals | Mid better overall; blend weight 0.05; a hint on totals only |
| Top 5% of tickets by stake | 29.9% of $1,295.36 (528 tickets) | 26.6% of $1,030.16 (300 tickets with a recorded price) |
| Dabble model edge of 3+ pp | 47.4% against 65.3% (38 legs, builder estimate vs no-vig) | 51.2% against 71.5% (86 legs, final model p vs raw implied) |

The two runs agree on every shared verdict. Different filters explain the different counts.

**What this report adds:** (a) a shadow maker-fill replay on single-leg quotes, which measures the adverse selection that the sibling could only bound (section 5); (b) the claimed 50–60c and 60–70c returns tested band for band (section 4.2); (c) a walk-forward blend of the mid with the book, and an open-versus-close split showing that the book-agreement gain is look-ahead (sections 6.3 and 6.4). For the repository list I rely on CLA-196 and did not repeat its tests (section 1, row 6).

---

## 3. Data and method

### 3.1 Panels

| Panel | Rows | Dates | Content | Source |
|---|---:|---|---|---|
| Tracked Kalshi legs | 32,368 graded (30,273 with a quote 5c wide or tighter) | Dec 3–26, 22 slates | NBA player props (5,432 YES floors, 9,881 NO ceilings), NHL points (2,368 NO, 61 YES), NCAAB moneyline, spread and total (14,626). First and last pre-game quote, lowest ask seen, result. | `CLA-185_scripts/featx.jsonl` |
| NCAAB legs with a sportsbook line | 13,094 (12,145 tight) | Dec 3–26, 20 slates | The NCAAB legs above joined by ESPN game id to DraftKings open and close moneyline, spread and total | `CLA-194_scripts/ncaab_bk.jsonl` (built here) |
| Placed legs | 7,676 priced | Oct 21–Dec 25, 46 dates | Real placements, all six sports, with the Protected Pick marker | `CLA-103_scripts/panel_plc.jsonl` |
| Placed tickets | 300 with a recorded ticket price (of 551 core-sport tickets) | From Sep 23, 50 dates | Stake in dollars, ticket price, every leg graded | `CLA-185_scripts/placed.jsonl` |
| Dabble legs | 632 with a Dabble price; 605 also with a model probability | Nov 3–Dec 25, 29–30 dates | Graded slip legs | `CLA-088_scripts/legs_u.jsonl` |

The tracked panel has no NFL, NCAAF or MLB legs. Those sports enter only through the placed-leg panel (228 NFL and 30 NCAAF legs at 90c+, no MLB).

### 3.2 Definitions

- **Ask**: what we would pay for our side. **Mid**: `(ask + bid) / 2`. **Tight**: ask minus bid of 5c or less.
- **Hit − ask** is the taker's result per contract in points; divided by the ask it is the return before fees. **Hit − mid** is the calibration gap.
- **Fees** (schedule used by the Freebuff studies): taker `0.07·p·(1−p)` per contract, maker `0.0175·p·(1−p)`, before per-order rounding. At 93c that is 0.46c and 0.11c.
- **Standard errors** are clustered by slate date throughout. Brier differences are paired per leg.

### 3.3 Walk-forward design

- **Band and side shifts** (section 4.4): a shift per cell equals `sum(hit − mid) / (n + 200)` over strictly earlier dates. The first five dates only train; 17 dates are scored.
- **Maker replay** (section 5): the decision uses only the first quote of the day. The fill uses later pre-game quotes. The outcome comes after the game. Nothing is fitted.
- **Sportsbook fair** (section 6): the margin and total error distributions come from the 1,316 lined NCAAB games played before Dec 3. Every scored leg is on Dec 3 or later. The blend weight is refitted each date on earlier dates only.
- **Stake and Dabble tables**: descriptive splits with an early/late check, because the samples are too small for a fitted model.

### 3.4 Tooling

Python and DuckDB were refused in this runner. Every number comes from single-line `jq` programs, saved with check values in `CLA-194_scripts/README.md`. The prototype in section 10 has **not been executed**. External figures (the wallets' returns, the Becker and CEPR numbers) are quoted from the audit note and were not re-verified; web access is withheld in this runner.

---

## 4. Recipe 1 — the entry-price band

### 4.1 Hit rate by price band, tracked legs

Last pre-game quote, tight quotes only.

| Ask band | Legs | Dates | Hit | Mean ask | Mean mid | Hit − ask (SE) | Hit − mid (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 10–30c | 11 | 7 | 9.1% | 25.8c | 25.1c | −16.7 (10.2) | −16.0 (10.2) |
| 30–50c | 278 | 21 | 47.5% | 43.7c | 43.1c | +3.7 (3.2) | +4.4 (3.2) |
| **50–70c** | 2,533 | 22 | 62.3% | 62.7c | 62.0c | **−0.4 (1.1)** | +0.3 (1.1) |
| 70–90c | 16,023 | 21 | 80.5% | 80.8c | 80.0c | −0.3 (0.2) | +0.6 (0.2) |
| 90–95c | 6,406 | 22 | 91.5% | 92.0c | 91.0c | −0.6 (0.3) | +0.5 (0.3) |
| 95c+ | 5,022 | 22 | 95.9% | 97.0c | 95.8c | −1.2 (0.3) | +0.0 (0.3) |
| All tight | 30,273 | 22 | 83.5% | 84.0c | 83.1c | −0.5 (0.2) | +0.5 (0.2) |

No band beats its ask. Every band is within about half a point of its mid.

### 4.2 The exact claimed bands

| Band | Panel | Legs | Hit | Ask | Hit − ask (SE) | Return before fees | Claimed return | Fee per contract |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 50–60c | tracked | 636 | 54.3% | 55.3c | −1.1 (2.3) | −1.9% | +15.2% | 1.7c |
| 60–70c | tracked | 1,897 | 65.0% | 65.2c | −0.2 (1.1) | −0.3% | +31.1% | 1.6c |
| 50–60c | placed | 163 | 59.5% | 55.3c | +4.2 (3.2) | +7.6% | +15.2% | 1.7c |
| 60–70c | placed | 306 | 66.3% | 64.8c | +1.6 (2.8) | +2.4% | +31.1% | 1.6c |

A +31.1% return at a 65.2c ask needs an 85.5% hit rate. The tracked 60–70c legs hit 65.0%, which is 17.8 standard errors short. The 50–60c claim needs 63.7% and sits 4.1 standard errors above ours. The placed legs look better (50–70c pooled: +2.5 pp, SE 2.1, 469 legs) but the gap is not distinguishable from zero and the fee takes about 1.6c of it.

By sport at 50–70c (tracked): NBA 816 legs, +0.0 pp (SE 1.8); NCAAB 1,491 legs, −0.1 pp (1.6); NHL 226 legs, −4.5 pp (3.4).

The wallet's edge was described as sharp external odds against a stale order book in tennis. The band is where that trader happened to find stale prices, not a property of 50–70c contracts. On our six sports the band carries no edge.

### 4.3 "Below 30c loses" — true, and it is the spread

We almost never hold a leg under 30c, so I looked at the other side of our own legs. Whoever takes the opposite side of a leg we hold at a 92c bid pays `1 − 0.92 = 8c`.

| Opposite-side price | Legs | Hit | Price paid | Hit − price (SE) | Hit − mid (SE) | Return |
|---|---:|---:|---:|---:|---:|---:|
| Under 5c | 1,611 | 2.4% | 3.5c | −1.1 (0.4) | −0.2 (0.4) | −31.8% |
| 5–10c | 7,232 | 6.4% | 7.7c | −1.3 (0.3) | −0.2 (0.3) | −16.4% |
| 10–30c | 17,185 | 17.4% | 18.7c | −1.4 (0.3) | −0.4 (0.3) | −7.3% |
| 30–50c | 3,865 | 33.6% | 35.5c | −1.9 (0.8) | −1.1 (0.8) | −5.3% |

The loss in points is about the same in every band (1.1 to 1.9). It looks catastrophic under 10c only because it is divided by a small price. Against the mid the cheap side is short by 0.2 to 0.4 points, which is the same small tilt that leaves our favourite side 0.5 points above its mid. Our 5–10c figure (−16.4%) matches the Becker figure quoted in the audit (5c contracts win 4.18%, a −16.4% return).

So the exclusion rule is right, and our ticket construction already obeys it. It offers no new information about which 90c+ legs to hold.

### 4.4 Walk-forward: does a band or side shift beat the mid?

| Scored set | Legs | Dates | Brier, mid | Ask − mid | Pooled shift | Band | Side | Band × side | Band × side × class |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All tight | 23,407 | 17 | 0.12640 | +0.00003 (0.00005) | −0.00002 (0.00001) | +0.00004 (0.00004) | 0.00000 (0.00002) | +0.00005 (0.00005) | +0.00018 (0.00009) |
| Mid 90%+ | 7,563 | 17 | 0.05380 | +0.00005 (0.00005) | −0.00001 (0.00001) | −0.00001 (0.00001) | −0.00001 (0.00002) | −0.00001 (0.00003) | +0.00005 (0.00004) |
| Ask 50–70c | 1,970 | 17 | 0.22956 | −0.00008 (0.00017) | −0.00010 (0.00008) | +0.00053 (0.00043) | −0.00005 (0.00010) | +0.00043 (0.00042) | +0.00075 (0.00043) |

Entries are Brier change against the mid (negative is better) with standard errors. Band-keyed shifts make the forecast slightly worse; the finest split makes it clearly worse. The only negative entry with any weight is the single pooled shift, worth 0.00002 on a Brier score of 0.126.

**Recipe 1 verdict: reject.** No band, and no band-by-side cell, improves hit rate or calibration.

---

## 5. Recipe 2 — probe, then rest maker orders

### 5.1 The replay

For each leg whose **first** quote of the day asked 90c or more with a spread of 5c or less (5,623 legs, 22 dates):

1. *Probe*: record the first ask and first bid.
2. *Rest*: post a buy one tick above the first bid (at the bid when the spread is 1c).
3. *Fill*: the order fills if any later pre-game quote shows an ask at or below the rest price.
4. *Settle*: grade the leg.

The tracker logs a row only when a quote changes, so this counts a fill only when the quoted ask comes down to us. Fills from sellers hitting our bid without a quote change are missed. The fill rate is a lower bound and the filled set is the most adverse part of what a real order would catch.

### 5.2 Result at 90c+

| | Legs | Hit | Price paid | Hit − price (SE) |
|---|---:|---:|---:|---:|
| Take every leg at the first ask | 5,623 | 92.7% | 94.1c | −1.40 (0.32) |
| Take every leg at the last ask | 5,623 | 92.7% | 93.7c | −1.01 (0.29) |
| **Rest: filled** | 1,628 (29.0%) | **91.4%** | 91.9c | −0.47 (0.58) |
| Rest: never filled | 3,995 | **93.2%** | (first ask 94.3c) | −1.09 (0.39) vs first ask |

- Resting saves 1.71c on the legs that fill. It turns a 1.4-point taker loss into roughly break-even: −0.47 points (SE 0.58) before a maker fee of about 0.13c.
- **The filled legs hit 1.84 points less often than the unfilled ones (SE 0.76, z = −2.4).** Their mid fell 1.0c between first and last quote; the unfilled legs' mid rose 0.4c.
- Measured against the **last** mid, filled and unfilled legs are equally well calibrated (difference +0.23 points, SE 0.74). The latest quote already carries everything the fill tells you.

In dollars per 100 contracts: taking at the first ask costs $94.11 plus $0.39 in fees and returns $92.71 on average, a loss of $1.79. A filled resting order costs $91.87 plus $0.13 and returns $91.40, a loss of $0.60. Resting is the cheaper way to buy, and it buys a worse set of legs.

For a parlay the hit rate is what compounds. Sixteen independent legs at 93.2% all hit 32.6% of the time; sixteen at 91.4% do so 23.7% of the time.

### 5.3 By class and period

| Class (first ask 90c+) | Legs | Fill rate | Filled: hit | Filled: hit − rest price (SE) | Unfilled: hit | Filled − unfilled hit (SE) |
|---|---:|---:|---:|---:|---:|---:|
| NBA NO ceilings | 2,891 | 34.4% | 91.5% | −0.5 (0.7) | 93.5% | −2.0 (0.9) |
| NBA YES floors | 926 | 30.5% | 88.7% | −2.4 (1.8) | 91.3% | −2.7 (2.2) |
| NHL NO ceilings | 444 | 33.1% | 94.6% | +3.7 (1.9) | 88.6% | **+6.0 (2.0)** |
| NCAAB spreads | 783 | 12.0% | 95.7% | +1.1 (1.7) | 96.5% | −0.8 (1.8) |
| NCAAB totals | 418 | 14.1% | 88.1% | −2.4 (2.2) | 91.9% | −3.8 (2.4) |
| NCAAB moneyline | 161 | 31.1% | 92.0% | −1.7 (4.0) | 97.3% | — |
| Dec 3–12 | 1,812 | 37.8% | 90.5% | −1.1 (1.2) | 92.8% | — |
| Dec 13–26 | 3,811 | 24.7% | 92.1% | +0.0 (0.6) | 93.4% | — |

The adverse pattern holds in NBA ceilings, NBA floors and NCAAB totals. NHL ceilings run the other way on 147 filled legs over 15 dates; I would not act on one class with that sample, in either direction.

Other first-ask bands, for completeness: at 70–90c (9,362 legs) 35.2% fill and filled legs hit 0.8 points above the rest price (SE 0.6); at 50–70c (1,231 legs) 45.2% fill, +1.1 (SE 2.6). Neither is distinguishable from zero.

### 5.4 Agreement with earlier work

- The Freebuff maker-fill audit on 850,186 Kalshi quote rows found bid fills of 7.8% to 19.7%, adverse selection of −5.8 to −8.4 points and a fill-conditional return of −1.2% to −2.8%, with no positive cell out of 71.
- The mid-probability maker study found a maker order 1c under the ask returning −1.97% and −1.58% against +0.15% and +0.51% for the taker, at fill rates of 31% to 32%. My fill rate (29% to 35%) agrees.
- CLA-185 found that when a 90c+ mid falls 2c or more, the later quote is the right one (88.1% hit against a 91.6c first quote).

### 5.5 Why it does not transfer to our tickets

Every Kalshi ticket we place is a combo priced by request-for-quote with Protected Picks on. There is no resting order on a single leg to accumulate. The only analogue is to wait and ask for a new quote, and the result above says what that buys: when the leg gets cheaper, it got cheaper for a reason.

**Recipe 2 verdict: reject as a way to raise leg accuracy.** Keep "ask fell to the rest price since first look" as a logged flag. Do not use it as a veto: against the current mid it adds nothing.

---

## 6. Recipe 3 — sportsbook fair minus market price

### 6.1 What could be tested

The rule needs a devigged sportsbook probability next to a Kalshi price for the same leg. The only tracked class with a readable sportsbook line is NCAAB (DraftKings moneyline, spread and total in the ESPN summaries). Sportsbook prop prices for the tracked NBA and NHL legs sit in compressed parquet that this runner cannot read.

For each NCAAB leg I built the book-implied probability of our side two ways:

- **Close-based**: DraftKings closing line. This is an upper bound, because the close is later than most last Kalshi quotes (median gap one hour, upper quartile two hours).
- **Open-based**: DraftKings opening line. Strictly earlier information.

Moneyline legs use the proportional devig. Spread and total legs at alternate lines use the empirical distribution of `margin + spread` and `total − line` over the 1,316 lined games before Dec 3 (standard deviations 11.7 and 16.9 points). Only 49 of 13,094 joined legs sit more than 25 points from the Kalshi mid, so the team orientation parse is sound.

### 6.2 The 3-point rule

Gap = book-implied probability minus the last Kalshi ask. Tight quotes.

**Close-based (upper bound), all prices**

| Gap | Legs | Hit | Ask | Mid | Book | Hit − ask (SE) | Hit − mid (SE) | Hit − book (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Below −3 | 2,001 | 79.4% | 81.7c | 80.4c | 76.5% | −2.2 (1.3) | −1.0 (1.3) | +2.9 (1.3) |
| −3 to 0 | 7,649 | 86.6% | 87.7c | 86.6c | 86.2% | −1.1 (0.4) | +0.0 (0.4) | +0.4 (0.4) |
| 0 to +3 | 2,122 | 81.6% | 80.0c | 79.2c | 81.0% | +1.5 (1.3) | +2.4 (1.3) | +0.6 (1.3) |
| **Above +3 (the buy zone)** | 373 | **70.0%** | 71.0c | 70.2c | **77.0%** | −1.0 (4.3) | −0.3 (4.3) | **−7.0 (4.2)** |

**Open-based (no look-ahead), all prices**

| Gap | Legs | Hit | Ask | Mid | Book | Hit − ask (SE) | Hit − mid (SE) | Hit − book (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Below −3 | 3,529 | 82.8% | 83.1c | 81.9c | 77.2% | −0.3 (0.9) | +0.9 (0.9) | +5.6 (0.9) |
| −3 to 0 | 5,558 | 88.7% | 89.5c | 88.3c | 88.0% | −0.7 (0.5) | +0.4 (0.5) | +0.8 (0.5) |
| 0 to +3 | 2,141 | 80.7% | 82.1c | 81.1c | 83.3% | −1.4 (1.2) | −0.5 (1.2) | −2.6 (1.1) |
| **Above +3** | 917 | **67.8%** | 70.1c | 69.3c | **76.0%** | −2.2 (2.3) | −1.5 (2.3) | **−8.1 (2.4)** |

In the buy zone the legs land on the Kalshi mid and 7 to 8 points below the book fair. Restricting to Kalshi quotes within an hour of tip does not rescue it: 204 legs, hit 69.1% against a 72.7c ask and a 78.5% book fair.

At an ask of 90c or more the buy zone barely exists (19 legs close-based, 40 open-based). The rule cannot select 90%+ legs because a book fair 3 points above a 92c ask is nearly impossible.

### 6.3 Which forecast is better, and does blending help?

| Scored set | Legs | Brier, mid | Book close − mid | Book open − mid | Our `cal_p` − mid | min(mid, close) − mid | min(mid, open) − mid |
|---|---:|---:|---:|---:|---:|---:|---:|
| All tight | 12,145 | 0.11851 | +0.00098 (0.00044) | +0.00271 (0.00045) | +0.00995 (0.00124) | +0.00092 (0.00037) | +0.00210 (0.00043) |
| Mid 90%+ | 5,114 | 0.05108 | +0.00044 (0.00020) | +0.00078 (0.00024) | +0.00415 (0.00039) | +0.00051 (0.00019) | +0.00075 (0.00025) |
| Quote within 1 h of tip | 7,275 | 0.12246 | +0.00121 (0.00063) | — | — | — | — |

The Kalshi mid beats the book-derived fair in every row, including when the book is the close. The book-derived fair in turn beats our NCAAB `cal_p` by a wide margin.

Walk-forward blend, `p = mid + λ·(book − mid)`, λ refitted on earlier dates (8,594 scored legs on 15 dates, 3,694 at mid 90%+):

| Book input | Fit on | Scored on | Brier change vs mid (SE) | Final λ (range) |
|---|---|---|---:|---|
| Close | all | all | +0.00006 (0.00003) | 0.05 (−0.05 to 0.19) |
| Close | all | mid 90%+ | +0.00001 (0.00001) | same |
| Close | mid 90%+ | mid 90%+ | −0.00001 (0.00001) | 0.12 |
| Close | mid 90%+, totals | 1,436 totals | −0.00029 (0.00016) | 1.29 (0.66 to 1.29) |
| Close | mid 90%+, spreads | 2,141 spreads | +0.00001 (0.00002) | −0.04 |
| Open | all | all | −0.00007 (0.00005) | −0.22 |
| Open | mid 90%+ | mid 90%+ | +0.00004 (0.00003) | −0.03 |
| Open | mid 90%+, totals | 1,436 totals | +0.00018 (0.00019) | 0.66 |

The learned weight on the book is near zero, and negative for the open. The one cell with a hint of gain is totals with the closing line (z = −1.8), and it vanishes when the open is used.

### 6.4 An agreement gate at 90%+

Among 5,114 tight legs with a mid of 90% or more:

| Split | Flagged | Other | Hit, flagged | Hit, other | Contrast in hit − mid (SE) |
|---|---:|---:|---:|---:|---:|
| Book close also 90%+ vs not | 4,626 | 488 | 95.1% | 89.1% | +2.3 (1.2) |
| … Kalshi quote within 1 h of tip | 2,532 | 337 | — | — | +0.8 (1.4) |
| … Kalshi quote more than 1 h before tip | 2,094 | 151 | — | — | +4.9 (2.8) |
| Book open also 90%+ vs not | 4,624 | 490 | 94.7% | 92.5% | −0.9 (1.4) |
| Close, totals only | 1,829 | 310 | — | — | +3.1 (1.8) |
| Close, spreads only | 2,669 | 165 | — | — | +0.7 (2.9) |

Legs the closing line disagrees with hit 89.1%, against a 91.0c mid, and the shortfall has the same sign in both halves of the sample (−2.1 points on Dec 3–14, −1.5 on Dec 15–26). But the gain sits in legs whose Kalshi quote is more than an hour older than the close. That is the close knowing something the old quote did not, which is look-ahead. With the open, which is clean, there is nothing.

**Recipe 3 verdict: reject as a leg selector.** The 3-point buy zone fails outright. A "book disagrees at 90%+" flag on totals is worth logging with proper timestamps (section 10), because the only way to settle it is a book snapshot taken before the Kalshi quote.

A practical limit: the pre-bet audit bans NCAAB on Kalshi tickets, so the only class where this could be tested is one we do not place. The rule would need sportsbook prop prices to matter for NBA, NHL or NFL legs.

---

## 7. Recipe 4 — NO at the tail against YES-biased flow

Hit minus mid by side, tight tracked legs:

| Band | NO legs | NO: hit − mid (SE) | YES legs | YES: hit − mid (SE) |
|---|---:|---:|---:|---:|
| 50–70c | 1,433 | −0.7 (1.4) | 1,100 | +1.5 (1.8) |
| 70–90c | 9,907 | +0.8 (0.3) | 6,116 | +0.2 (0.5) |
| 90–95c | 4,297 | +0.8 (0.4) | 2,109 | −0.2 (0.7) |
| 95c+ | 3,965 | −0.2 (0.3) | 1,057 | +0.8 (0.7) |

By class at 90c+:

| Class | 90–95c legs | Hit | Mid | Hit − mid (SE) | 95c+ legs | Hit | Mid | Hit − mid (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA NO ceilings | 2,008 | 92.3% | 91.1c | +1.2 (0.5) | 1,256 | 94.8% | 95.5c | −0.8 (0.7) |
| NBA YES floors | 982 | 90.5% | 90.8c | −0.3 (0.7) | 219 | 95.4% | 95.1c | +0.4 (1.3) |
| NHL NO ceilings | 576 | 91.8% | 91.0c | +0.8 (1.1) | 123 | 95.1% | 94.5c | +0.6 (2.2) |
| NCAAB spread NO | 774 | 91.3% | 91.4c | −0.0 (0.9) | 2,099 | 96.5% | 96.3c | +0.2 (0.5) |
| NCAAB total NO | 939 | 91.2% | 90.5c | +0.7 (1.2) | 487 | 94.9% | 95.6c | −0.7 (1.5) |
| NCAAB total YES | 947 | 91.0% | 91.0c | +0.1 (1.2) | 473 | 94.5% | 95.0c | −0.5 (1.1) |

NO runs ahead of YES at 90–95c and behind it at 95c+. The NBA ceiling cell that looks best (+1.2 at 90–95c) is followed by −0.8 at 95c+. Sibling brief CLA-188 reached the same reading on a different extract, and the Freebuff retail-YES-bias study measured the NO-minus-YES gap at −2.0 and −3.1 points, opposite to the hypothesis.

The walk-forward side shift in section 4.4 changes Brier by 0.00000 (SE 0.00002) overall and −0.00001 at 90%+.

**Recipe 4 verdict: reject as a leg tilt.** NO ceilings and YES floors are each priced to their mid.

*Unplanned observation.* NCAAB YES legs at 95c+ on spreads and moneylines hit 363 of 365 (250 of 252 spreads, 113 of 113 moneylines) against a mid near 96.8c, where about 12 misses were expected. With about 50 cells in these tables and two misses driving the estimate, I do not read it as a finding. The finest walk-forward shift, which would have picked it up, made the 90%+ forecast worse (section 4.4), and the class is banned on Kalshi tickets.

---

## 8. Recipe 5 — conviction-weighted sizing

The wallet put 51.5% of its capital into the top 5% of its fills. Our tickets by stake, core sports, fully graded, with a recorded ticket price:

| Stake | Tickets | Dates | Staked | Wins | Wins expected at ticket price | Mean legs | Leg hit rate | Paid out |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Under $1 | 53 | 17 | $48.63 | 1 | 2.55 | 28.6 | 82.3% | $1.14 |
| $1 to $2.50 | 135 | 32 | $221.10 | 5 | 6.01 | 28.0 | 82.3% | $23.14 |
| $2.50 to $5 | 69 | 25 | $277.39 | 1 | 1.58 | 34.0 | 82.3% | $11.86 |
| $5 to $10 | 25 | 11 | $176.49 | 1 | 0.35 | 17.3 | 66.7% | $32.32 |
| $10 and up | 18 | 9 | $306.55 | 0 | 0.64 | 17.5 | 75.2% | $0.00 |
| **All** | **300** | **50** | **$1,030.16** | **8** | **11.14** | 27.9 | 81.2% | $68.45 |

"Paid out" is stake divided by ticket price on tickets whose legs all hit; partial Protected Pick refunds are not modelled.

- The largest 5% of tickets (15 tickets, $273.97, 26.6% of dollars) won 0 against 0.62 expected. Their legs hit 73.3%; the other 285 tickets' legs hit 81.5%.
- Stakes of $5 and more went on shorter tickets built from lower-priced legs. Larger stake did not track better legs.

With 8 winning tickets the table cannot say whether concentration would pay. It can say that our larger stakes have not been on our more accurate legs, so there is no "conviction" signal in the history to weight by. CLA-186 already rejected Kelly sizing on 90%+ legs, and the standing sizing rule from CLA-080 stays.

**Recipe 5 verdict: reject.** Sizing is outside leg accuracy, and the evidence does not support copying it.

---

## 9. Read-across to Dabble 16-leg slips

Dabble has no order book, so the execution recipes do not apply. Two pieces do.

**Price bands.** 632 graded legs with a Dabble price hit 68.8% against an implied 66.1% (+2.7 points, SE 2.0). Legs implied at 80% or more: 99 legs on 11 dates hit 91.9% against 87.3% implied (+4.6, SE 1.6).

**The gap rule with our model as the fair value.** Gap = model probability minus Dabble-implied probability (605 legs, 29 dates):

| Model − implied | Legs | Dates | Hit | Implied | Model | Hit − implied (SE) | Hit − model (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| −3 to 0 | 130 | 17 | 65.4% | 64.4% | 63.2% | +1.0 (4.0) | +2.2 (4.0) |
| 0 to +3 | 376 | 29 | 74.2% | 69.2% | 70.0% | +5.0 (2.3) | +4.2 (2.2) |
| **Above +3** | 86 | 14 | **51.2%** | 59.2% | 65.7% | −8.1 (6.6) | **−14.5 (5.7)** |

- Legs where the model claims 3+ points over the Dabble price hit 51.2%. The rest hit 71.5%.
- The pattern is in both leagues with data: NBA 50 legs at 52.0%, NHL 36 legs at 50.0%.
- Brier: Dabble-implied 0.20057; model minus implied +0.00136 (SE 0.00082); min(model, implied) minus implied +0.00019 (SE 0.00022).
- With a sportsbook fair instead of our model the sample is 143 legs on 5 dates (hit 67.1% against 66.7% book), too thin to read.

Limits: 79 of the 86 flagged legs fall on or before Dec 5, so there is no forward half to confirm it, and the contrast against the Dabble price (about −12 points) is under two standard errors. It is a shadow flag, not a rule. The direction agrees with CLA-088 (unmodelled legs were the best) and CLA-111.

**For the 16-leg builder:** do not rank or admit legs on model-minus-price edge. Log `min(model, implied)` beside the current rank.

---

## 10. Implementable output

### 10.1 Feature definitions

All features use information available at the decision time stamped on the row.

| Feature | Definition | Used for |
|---|---|---|
| `mid` | `(ask + bid) / 2`, own side, when bid > 0 | Probability of record |
| `tight` | `ask − bid ≤ 0.0501` | Eligibility to score |
| `entry_band` | Own ask in `00-30, 30-50, 50-70, 70-90, 90-95, 95+` | Telemetry |
| `opp_longshot_px` | `1 − bid` | Telemetry (cost borne by the other side) |
| `first_ask`, `first_bid` | First quote of the leg on the slate | Maker replay |
| `rest_px` | `first_bid + 0.01`, or `first_bid` when that would touch the ask | Maker replay |
| `shadow_fill` | `min_ask_since_first ≤ rest_px` | Flag `ASK_FELL_TO_REST_PX` |
| `book_fair` | Devigged sportsbook probability of our side; for alternate lines, the empirical error distribution around the main line from strictly earlier games | Flags below |
| `book_gap` | `book_fair − ask` | Flag `BOOK_EDGE_GT3` when above 0.03 |
| `book_age_min` | Kalshi quote time minus book read time, minutes | Scoring eligibility: 0 to 20 minutes only |
| `BOOK_DISAGREES_90` | `mid ≥ 0.90` and `book_fair < 0.90` | Shadow flag |
| `BOOK_AFTER_QUOTE` | `book_age_min < 0` | Row is excluded from scoring |
| `dabble_model_edge` | `model_p − 1/decimal` | Flag `DABBLE_MODEL_EDGE_GT3` when above 0.03 |
| `p_rank_dabble` | `min(model_p, 1/decimal)` | Shadow rank for 16-leg slips |

Thresholds are frozen as of 2026-12-27: tight 5c, book gap 3 points, book staleness 20 minutes, Dabble edge 3 points, tick 1c.

### 10.2 Pseudocode

```
for leg in candidate_legs(core six sports only):
    mid   = (ask + bid) / 2 if bid > 0 else None
    row   = {p_record: mid if tight else None, entry_band, opp_longshot_px}

    # recipe 2
    rest_px = first_bid + 0.01 if first_bid + 0.01 < first_ask else first_bid
    if min_ask_since_first <= rest_px:  flag ASK_FELL_TO_REST_PX

    # recipe 3
    if book_fair is not None:
        if book_read_time > quote_time:           flag BOOK_AFTER_QUOTE   # never scored
        if book_fair - ask > 0.03:                flag BOOK_EDGE_GT3
        if mid >= 0.90 and book_fair < 0.90:      flag BOOK_DISAGREES_90

    # Dabble
    if dabble_decimal and model_p:
        if model_p - 1/dabble_decimal > 0.03:     flag DABBLE_MODEL_EDGE_GT3
        p_rank_dabble = min(model_p, 1/dabble_decimal)

    write(row)          # no probability is changed, no leg is blocked
```

The prototype is `CLA-194_scripts/cla194_sharp_recipe_shadow.py` (JSONL in, JSONL out, `--selftest`). **It has not been executed.** It opens no database and calls no API.

Standing rules are untouched by the sidecar: Protected Picks stay on for every Kalshi parlay, `*PROT` stays mandatory on every YES player prop (the row carries `is_prot`), Dabble slips stay at exactly 16 legs, and a capped ceiling rung is replaced by a different player, never by a tighter rung.

### 10.3 Shadow-output schema (`cla194_sharp_recipe_shadow_v1`)

| Field | Type | Note |
|---|---|---|
| `schema` | string | `cla194_sharp_recipe_shadow_v1` |
| `leg_id`, `sport`, `side`, `is_prot` | string, string, string, bool | |
| `ask`, `bid`, `mid`, `width`, `tight` | float ×4, bool | Own side, dollars |
| `p_record` | float or null | The mid when tight; never altered here |
| `entry_band`, `opp_longshot_px`, `taker_fee` | string, float, float | |
| `first_ask`, `first_bid`, `rest_px`, `shadow_fill`, `rest_saving`, `maker_fee` | float ×3, bool or null, float, float | |
| `book_fair`, `book_gap`, `book_age_min`, `book_stale` | float, float, float or null, bool | |
| `dabble_implied`, `dabble_model_edge`, `p_rank_dabble` | float ×3 | Dabble legs only |
| `flags` | list of strings | `ENTRY_BELOW_30C`, `ENTRY_50_70C`, `ASK_FELL_TO_REST_PX`, `BOOK_EDGE_GT3`, `BOOK_DISAGREES_90`, `BOOK_AFTER_QUOTE`, `DABBLE_MODEL_EDGE_GT3` |

Joined after settlement on `leg_id`: `y` (1 hit, 0 miss, null void), slate date, game id.

### 10.4 Promotion criteria (frozen 2026-12-27)

These thresholds were set after seeing the tables above. They are pre-registered only for slates after 2026-12-27, and none of the December data in this report may count toward them.

A flag may be promoted only as a **veto that swaps in a different player or game at the same rung**, never as a probability bump. All of the following must hold on those later slates:

| # | Criterion | `ASK_FELL_TO_REST_PX` | `BOOK_DISAGREES_90` | `DABBLE_MODEL_EDGE_GT3` |
|---|---|---|---|---|
| 1 | Flagged graded legs, new slates | 1,000+ at mid 90%+, 15+ dates | 600+ at mid 90%+, 30+ dates, book read 0–20 min before the quote | 150+, 30+ dates |
| 2 | Flagged minus unflagged `hit − p_record` | ≤ −2.0 points, z ≤ −2.5 | ≤ −2.0 points, z ≤ −2.5 | ≤ −6.0 points vs Dabble-implied, z ≤ −2.5 |
| 3 | Same sign in both halves of the window | required | required | required |
| 4 | Same sign in at least two sports | required | at least two of totals, spreads, props | NBA and NHL |
| 5 | Walk-forward shift keyed on the flag beats `p_record` on Brier | paired z ≤ −2 | paired z ≤ −2 | paired z ≤ −2 |
| 6 | Top-16-by-mid one-per-game sets with flagged legs swapped out | higher leg hit rate and no fewer perfect slates | same | higher 16-of-16 count on rebuilt slips |

Standard errors are date-clustered. **Kill rule:** if after 30 new dates criterion 2 sits inside ±1 point, delete the flag.

Today's standing against these: `ASK_FELL_TO_REST_PX` fails criterion 2 (the contrast against the mid is +0.2 points). `BOOK_DISAGREES_90` has −2.3 points with the closing line, −0.8 when the Kalshi quote is within an hour of that close, and +0.9 with the opening line. `DABBLE_MODEL_EDGE_GT3` has 86 legs and no forward half. `BOOK_EDGE_GT3`, `ENTRY_50_70C` and `ENTRY_BELOW_30C` are logged for the record and have no promotion path.

---

## 11. Impact on the brief's priorities

| Priority | Finding | Action |
|---|---|---|
| Protected star floors | NBA YES floors are priced to the mid (90–95c: 90.5% against 90.8c). Placed `*PROT` YES legs hit 83.8% at 90–95c (198 legs, 5 dates) and 98.5% at 95c+ (66 legs), as CLA-171 and CLA-178 found. Maker-filled NBA floors hit 88.7% against 91.3% unfilled. | No recipe selects better floors. Keep the existing price floor on `*PROT` YES legs (95c in CLA-178; CLA-196 re-confirms it at 96c+). |
| Right-tail breakouts (NO ceilings) | NBA NO ceilings: +1.2 points over the mid at 90–95c, −0.8 at 95c+. No NO-over-YES tilt. | None. |
| Tail-total and spread boosters | NCAAB totals and spreads at 90c+ are calibrated to the mid. The sportsbook line adds nothing once look-ahead is removed. No Kalshi price history exists for NBA, NHL, NFL, NCAAF or MLB tail totals, so the gap rule cannot be scored there. | Log `BOOK_DISAGREES_90` on totals with timestamps. |
| Dabble 16-leg accuracy | Model-over-price edge marks the worst legs (51.2% against 71.5%). | Do not rank on edge; log `p_rank_dabble`. |
| Combo multiplier efficiency | Resting saves 1.7c a filled leg at 90c+ on single contracts and costs 1.8 points of hit rate. Combos are request-for-quote, so the saving is not available anyway. | None. |
| Pre-bet and post-mortem auditing | First ask, lowest ask since first look and book gap are cheap to log. | Add the sidecar row to the audit record; tag misses with the flags in post-mortems. |

---

## 12. Limitations

- **Coverage.** The tracked panel is NBA props, NHL points and NCAAB lines for 22 dates in December. NFL, NCAAF and MLB appear only in the placed-leg band table.
- **No wallet data.** No Polymarket fills are on disk, and the wallets trade out-of-scope sports. I tested their mechanics on our markets, not their record. Their quoted returns are unverified.
- **Fill model.** The replay sees quote changes, not trades. It understates fills and overstates how adverse they are. The direction and size agree with the larger Freebuff maker audit.
- **Book fair for alternate lines** is derived from the main line and an empirical error distribution, not from posted alternate-line prices. A sharper book input could do better than the −0.001 to −0.003 Brier deficit measured here, though it would have to overturn a learned blend weight of about 0.05.
- **Close timing.** The DraftKings close post-dates most Kalshi quotes. Close-based results are upper bounds, and the one positive hint came from exactly that gap.
- **Multiple comparisons.** The band tables hold about 50 cells. A few |z| > 2 cells are expected by chance, and none survived the walk-forward shift test.
- **Small samples.** 8 winning tickets, 86 flagged Dabble legs, 19 buy-zone legs at 90c+.
- **Tooling.** Inline `jq` only. The Python prototype was written but never run.

---

## 13. Files

| File | Content |
|---|---|
| `research/claude_architect/reports/CLA-194_scripts/README.md` | Every program with check values, and traps |
| `…/CLA-194_scripts/ncaab_bk.jsonl` | 13,094 NCAAB Kalshi legs with book-implied probabilities from the DraftKings open and close |
| `…/CLA-194_scripts/ncaab_bk_ref.json` | Game lines and the pre-Dec 3 error distributions |
| `…/CLA-194_scripts/cla194_sharp_recipe_shadow.py` | Shadow sidecar prototype, **not executed** |

Reused, unchanged: `CLA-185_scripts/featx.jsonl`, `CLA-185_scripts/placed.jsonl`, `CLA-103_scripts/panel_plc.jsonl`, `CLA-088_scripts/legs_u.jsonl`, `CLA-044_scripts/analysis_2027.jsonl`.
