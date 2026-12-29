# Exp 18: IDEA-2026-11-29-40, Kalshi Liquidity Incentive Program (LIP) on our series (PAPER / DOCS ONLY)

**What was done:** public, unauthenticated reads only.
- Scripts: `exp18_lip_series.py`, `exp18_lip_active.py` (public `GET /incentive_programs`) and `exp18_lip.py`, which writes `exp18_idea40_results.json`.
- Raw API responses are in `exp18_cache/` and are not committed.
- Data was fetched 2026-11-29 08:28–08:29 PST.
- **No orders, no resting bids, no authenticated calls.** Every number below comes from the JSON.

## Verdict: KILL (high confidence for now)
**None of our series has an active or upcoming liquidity program.** Even if one did, a bankroll-sized resting order would earn less than the $1 minimum payout for each market's program.

**Strongest counterargument:**
- Kalshi says "all markets are potentially eligible", and programs are added and removed market by market. Our own NBA points series (Oct 5–6) and NFL prop series (Aug 3–28 2026, preseason) *did* carry programs before.
- So a future program on our props cannot be ruled out. Today's API snapshot covers today only.
- Against that: even the historical programs on our series required a Target Size of 500–1,000 contracts on **both** sides. Our resting size is about 7 contracts.

## Program rules (Help Center articles 13823851 and 16076644, read 2026-11-29)
- **End date:** January 1, 2027. Kalshi can end or modify the program at any time. The governing terms are at kalshi.com/regulatory/notices.
- **Eligibility:** most regular U.S. members. Excluded: affiliates and employees, introducing brokers, FCMs and their customers, and non-U.S. users.
- **Scoring:**
  - The order book is snapshotted once per second, at a random moment within each second.
  - The Reference Price is the first level, walking down from the best bid, where cumulative size reaches 1/5 of the Target Size.
  - Each order scores size × Discount Factor^(ticks below the Reference Price). Orders at or better than the Reference Price get full credit.
  - Scores are normalised per side. A snapshot is worth at most 2.0 in total (yes share plus no share).
- **When a snapshot does not count:** it is excluded unless both sides reach the Target Size. The payout is scaled by the fraction of non-excluded snapshots.
- **Target Size:** more than 100 and fewer than 20,000 contracts, required on each side.
- **Rewards:** $1–$1,000 per market per day. Periods last up to 31 days and may overlap.
- **Minimum payout:** $1.00, rounded down. It applies to **each market's program on its own**; sub-dollar amounts from several programs do not combine.
- **How eligibility is shown:**
  - The LIP article says "Active reward periods are clearly marked on market pages."
  - The separate "where to find them" article (16076644, dated Sep 29 2026) *does* say eligible markets show "a Rewards badge or diamond".
  - Ideas Bot's correction is therefore right about the LIP article but not about Kalshi's help docs overall.
  - The Rewards page is kalshi.com/incentives.
  - Program definitions are exposed by the public API `GET /incentive_programs`, with `period_reward` in centi-cents (Kalshi's IncentiveProgram schema).
- **Eligible series types:** the article does not limit them ("All Kalshi markets are potentially eligible").

## Which of our series are eligible (exact)
- **Active or upcoming now: none.**
- I checked 19 series one by one, with no auth:
  - Props: KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT, KXNBAPRA, KXNHLPTS, KXNHLGOAL, KXNFLRECYDS, KXNFLREC, KXNFLRSHYDS, KXNFLPASSYDS, KXNFLTD.
  - Game lines: KXNBASPREAD, KXNBATOTAL, KXNHLSPREAD, KXNHLTOTAL, KXNFLSPREAD, KXNFLTOTAL.
  - Combos: KXMVECROSSCATEGORY.
- **Whole market today:** 7,471 active liquidity programs across 426 series, plus 930 upcoming. Every one has Target Size 1,000.
  - Pools run from $30 to $1,000 per period, median $90; about $14.29 per day at the median.
  - The sports-like active series are futures and novelty markets, not per-game props or game lines. Examples: KXNHLSEASONGOALS 41, KXNFLNEXTTEAM 57, KXNCAAFTOPSEED 52.
- **History on our series** (all paid out, none overlapping Nov 6–27):

| series | programs | dates | pool | Target Size |
|---|---|---|---|---|
| KXNBAPTS | 8 | Oct 5–6 2026 | $100 | 500 |
| KXNFLPASSYDS | 71 | Aug 3–28 2026 | $20–50 | 1,000 |
| KXNFLTD | 29 | Aug 3–15 2026 | $20–50 | 1,000 |
| KXNFLRSHYDS | 27 | Aug 3–15 2026 | $20–50 | 1,000 |
| KXNFLRECYDS | 16 | Aug 10–28 2026 | $20–25 | 1,000 |

  - Every other series in our list has 0 programs on record.

## Bankroll (from repo files; real money and paper are kept separate)
- **Real Kalshi cash:** **<redacted>**. This is `balance_after` on the last real order, kalshi_nov29_NFL1000x_T4 at 2026-11-29 01:14:29 PT, in data/real_kalshi_combos.jsonl. It is cash only; the open positions on T1–T4 are not included.
- **Paper rolling track (illustrative, not money):** $9.46 current, $10.63 including pending stake (paper_trial rolling_50_100/bankroll.json). The "pending 9.46" in the Nov 28 report is this paper figure.
- Memory note from Nov 22: about $12.73 real.

## Share estimate (an upper bound, and only for a hypothetical eligible market)
- **Resting size:** $5.40 at about $0.75 a contract is about **7.2 contracts**, on one side only. LIP requires both sides of the market to reach the Target Size, which is other people's depth.
- **Share of one side:** at most 7.2/1,000 = 0.72%. **Share of the period score:** at most 0.36%. This assumes full distance credit on every snapshot and qualifying depth exactly at the Target Size.
- **Payout:**

| pool | our upper-bound reward | outcome |
|---|---|---|
| median active pool ($90) | **$0.32** | **below the $1 per-program minimum, so $0** |
| largest pool on the whole exchange ($1,000) | $3.60 | (bound only) |

- **Per resting contract-hour, upper bound:**
  - Median active program: **0.027¢**.
  - Historical programs on our series: median 0.038¢, max 0.96¢.
- **Visible depth vs Target Size:** in the Nov 28 11 AM capture, median top-of-book YES bid size was:

| market | median top-of-book YES bid size | share of markets ≥ 1,000 |
|---|---|---|
| NBA props | 18–41 contracts | 0–4.4% |
| NHL props | 25–27.5 contracts | — |
| Game lines | NBA spread 1,817; NHL spread 8,017; NHL total 3,001 | 64–87% |

  - Prop books are far below a 1,000 Target Size. Game lines are deep, which means professional makers already hold that depth.

## Against Exp 12 (quoted from exp12_idea33_results.json)
- **Maker P&L at fee 0:** −0.71 to +0.07 pts per filled contract across the 9 cells.
  - mid touch_any: −0.55 [−1.74, +0.68]
  - mid through_seller: −0.71 [−2.33, +0.90]
  - de-vig touch_any: +0.07 [−1.43, +1.50]
- **Hit-rate gap, filled minus unfilled (adverse selection):** −1.54 to −2.46 pts.
  - mid touch_any: −2.46 [−4.53, −0.34]
  - mid_floor through_seller: −1.54 [−3.85, +0.58]
  - de-vig touch_seller: −2.18 [−4.35, −0.09]
  - Ideas Bot's "about 1.5–2.5 pts" and "range, not a single −0.5" are **verified**.
- **Reward vs cost:** at the bound of 0.027¢ per contract-hour, a 6-hour rest earns about 0.16¢ per contract, roughly 1/10 to 1/15 of the 1.5–2.5¢ adverse-selection cost. Even the best historical program on our series (0.96¢ per hour) would need about 1.5–2.5 hours of uncontested full-credit resting per filled contract just to break even. And that program was preseason and is gone.

## Kill / proceed rule (Ideas Bot)
- **Kill if** none of our series is eligible **or** our share rounds below the $1 per-program minimum. **Both conditions hold.**
- No paper design is warranted. Re-check `GET /incentive_programs?series_ticker=…` only if Kalshi starts a regular-season props program. That is a cheap public read and needs no new process.

## Effect on real bet construction
**None.** No resting orders of any kind.
