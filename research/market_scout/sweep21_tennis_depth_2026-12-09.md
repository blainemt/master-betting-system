# Sweep 21: tennis heavy-favourite depth and combo data for Edge Scout E14 (Dec 9 2026)

Written by Kalshi Market Scout, Wed Dec 9 2026, about 6:15 PM PT. This is data supply for Edge Scout's paper forward test
(`research/edge_scout/new_markets/TENNIS_HEAVYFAV_PREREG.md`, frozen at commit ea1c17de6). It is descriptive only: no hypothesis
test and no verdict. Settled outcomes were not used in anything below. Only public, read-only GETs were made, with no orders and no RFQs.

Files:
- `sweep21_tennis_depth_2026-12-09.json` holds all numbers, per-event rows, prints and combo checks.
- `sweep21_tennis_book_snapshot_2026-12-09.json.gz` is the raw books.
- `sweep21_tennis_depth_snapshot.py` captures books (throttled 0.35 s per call).
- `sweep21_tennis_depth_analyze.py` computes depth.
- `sweep21_tennis_logged_trades.py` pulls prints around T-6h for the logged legs.

## 0. What the logged legs carry
`tennis_heavyfav_legs.jsonl` has 11 legs (ITF men 3, ITF women 8; all qualify). They hold only the hourly-candle close
bid and ask plus volume, with no book snapshots and no sizes. Kalshi has no public historical order book, so depth at T-6h for
those 11 legs cannot be rebuilt. Two substitutes are used:
- (1) A prospective book snapshot of currently open markets, in section 1.
- (2) Actual taker prints within ±60 min of each logged leg's T-6h, in section 2.

## 1. Depth at the ask (prospective snapshot, Dec 9 6:02 to 6:06 PM PT)
**Scan:**
- I scanned 159 open two-market events in KXATPCHALLENGERMATCH (17), KXITFMATCH (67) and KXITFWMATCH (75).
- KXWTAMATCH had 0 open events (off-season).
- 23 events had a heavy favourite (book mid ≥ 0.90). 2 were already in play, and 2 failed the 0.05 spread cap.
- That leaves **n = 19 pre-start events**, one row per event, which also makes each event its own cluster: ITF women 12, ITF men 6, Challenger 1.
- Time to scheduled start was <3 h for 2 events, 3–9 h (around the T-6h snapshot) for 6, and 9–24 h for 11.
- These snapshots are **prospective**: one moment (6 PM PT), not at each match's T-6h.

**Two routes to the same payoff.** "Favourite wins" can be bought as favourite YES (ask = 1 − best NO bid on the favourite
market) or as underdog NO (ask = 1 − best YES bid on the other market). Both pay $1 if the favourite wins. On ITF both pay $0.50 on a walkover, so
the routes are identical. On Challenger the walkover pays "a fair price" per market, so the two routes are equivalent except in that rare case.
- I merged both ladders.
- On 2 of 19 events (CAZMAR Challenger, TORGEO ITF men) the underdog-NO route was **1c cheaper** than the favourite's YES ask.
- **Fill tip:** always check both markets.

Medians below have event-bootstrap 95% CIs (4,000 resamples, seed 21).

| Metric (n = 19) | Median | 95% CI |
|---|---|---|
| Favourite YES ask | 0.94 | 0.93–0.95 |
| Spread | 0.02 | 0.01–0.03 |
| Taker fee per contract at the ask | $0.0040 | 0.0034–0.0046 |
| All-in cost per contract at the ask | $0.944 | 0.935–0.953 |
| $ at the best YES ask (favourite market only) | $238 | $176–$345 |
| Contracts at the best YES ask | 250 | 183–371 |
| $ at the best price, both routes | $394 | $238–$583 |
| $ within +1c of the ask, both routes | $1,446 | $453–$2,870 |
| $ within +2c | $3,939 | $1,359–$4,874 |
| $ within +3c | $7,313 | $2,397–$14,575 |

**Slippage vs the YES ask when walking the merged book, by order size:**

| Order | Fillable | No worse than the ask | Median slip | 95% CI |
|---|---|---|---|---|
| $25 | 19/19 | 16/19 (84%) | 0.0c | 0–0 |
| $100 | 19/19 | 14/19 (74%) | 0.0c | 0–0 |
| $500 | 19/19 | 9/19 (47%) | 0.05c | 0–0.61c |
| $1,000 | 19/19 | 5/19 (26%) | 0.52c | 0.27–1.30c |

**Thin tail:**
- 4 of 19 had under $30 at the best ask: GARCAR $6.51, TUPZIA $5.64, YORCIR $15.47 and TONSCH $28.83, all ITF women 9–15 h out.
- Their $100 slippage was 0.71c to 1.77c.

**Depth vs time to start:**
- 9–24 h out: median $215 at the ask, spread 0.03.
- 3–9 h out: $260 at the ask, spread 0.01.
- <3 h: about $10k at the ask (n = 2).

Books thicken and tighten into the start. This is directional only: n is small and it comes from a single snapshot.

**Net-of-fee framing:**
- The retrospective edge in the prereg is +1.5c per contract (95% CI −0.4 to +3.3c).
- At $100 per leg, slippage is about 0 on 74% of events, so execution costs nothing beyond the fee, and the fee is already in the prereg's cost.
- At $1,000 per leg, the median 0.5c slip would eat about a third of the +1.5c point estimate. For thin ITF women books 9–15 h out, slip runs 1.8–3.1c, which wipes it out.
- The practical ceiling is about $100–$500 per leg near T-6h.

**Fee note:** the logger uses an unrounded fee of 0.07·a·(1−a), while the per-contract centicent-rounded fee (the task formula) is up
to $0.00007 higher (for example, 0.0058 vs 0.005733 at 0.91). That is immaterial.

**Confidence:** medium that $100 per leg fills at the quoted ask on most qualifying ITF markets. Low on anything above $500, and
on Challenger and WTA (n = 1 and 0).

## 2. Real prints around T-6h on the 11 logged legs
Window: T-6h ±60 min. "Favourite-side buy" means a taker YES on the favourite market or a taker NO on the other market. Prints are
executed taker volume, so they are a lower bound on what was fillable, not the book.
- On 8 of 11 legs, some favourite-side volume printed at or below the logged candle ask.
- Median contracts at or below the ask: 11 (sorted: 0, 0, 0, 0.5, 3, 11, 38, 74, 104, 139, 754).
- Largest single favourite-side print: 546 contracts at 0.95 on LIZMON.
- 2 legs (CATSFI, MOTKON) had no favourite-side prints in the window, and 1 leg (BROISH) had prints only above the logged ask.
- **BROISH (ITF men):** logged ask 0.94 at the 10:00 AM PT candle close. At 10:16 AM PT a taker swept about 1,202 contracts at **0.95**, and
  nothing printed at 0.94. The 0.94 level was gone 16 minutes after the snapshot. The candle close is not a guaranteed fill (prereg
  caveat 10). A 1c miss on a +1.5c edge matters.

## 3. Combo quotes with tennis legs: none logged
**There are zero tennis legs in any of our quote logs.** I searched for KXATPCHALLENGERMATCH, KXITFMATCH, KXITFWMATCH, KXWTAMATCH and
KXATPMATCH in:
- data/real_kalshi_combos.jsonl (1,168 rows)
- data/real_kalshi_combos_backfill.jsonl (237 rows)
- research/bankroll_scaling/safe_leg_requote_log.jsonl (643 rows)
- research/bankroll_scaling/ticket_meta.jsonl (50 rows)
- research/strategy_lab/*rfq* and research/live_snipe/rfq_ladder/rfqs_created.jsonl

Every search came back with 0 matches, so no maker-cut estimate for tennis is possible. I did not send RFQs.

Eligibility is confirmed from GET /multivariate_event_collections. These tennis series are in all 4 open combo collections:
- KXMVESPORTSMULTIGAMEEXTENDED-R, KXMVECROSSCATEGORY-R and KXMVECROSSCATEGORY-SHARD1-R: 0 misses allowed, 2+ legs, opened Dec 9 11:58 AM PT.
- KXMVECROSSCATEGORY-1MISS-R: 1 miss allowed, 3–8 legs.

Each collection had Challenger 17, ITF men 21, ITF women 34 and WTA 0 events listed.

**What a tennis maker-cut estimate would need** (E2 definition, sweep16_E2_maker_cut.py: cut = (P + fee) / product of side-specific leg asks):
- At least 8 rounds of logged RFQ quotes on combos with tennis legs. This is the same bar as the E2 re-run.
- Each round logs per leg the side_ask at RFQ time (not ask_at_place, which holds the YES price on NO legs), plus posted_mult, quoted pct or price, quote age and contracts.
- Ideally a paired design: the same combo with and without the tennis legs at a similar target payout. This isolates the marginal cut a tennis leg adds.
- Only Bet Placer or Strategy Lab can create RFQs, under their own rules. This is a request for their logging, not something I ran.

**Prior:** the E2 cut on the Dec 3–4 fills was about 1.9x, and the best segment (college basketball game lines only) was about 1.08x.
- A +1.5c edge on a 0.94 leg is about +1.6% of price, so any combo cut above about 1.016 per leg erases it.
- Single-market buys at the ask are the right vehicle for this theory. Combos are very likely negative unless tennis cuts prove near 1.00. Confidence on that last point is low, because there is no tennis data.

## 4. Settlement rule flag for the prereg (verified from market `rules_secondary`, Dec 9)
Prereg §3 says scalar settlement "covers walkovers, retirements before completion and cancellations". The market rules say otherwise:
- **Retirement, default or disqualification after the first point:** the official winner resolves YES. This is a normal yes/no
  result, not scalar, so a favourite who retires mid-match is a loss.
- **Walkover or cancellation before the first point:** both markets settle at $0.50 (ITF men and women, 134 and 150 markets checked) or at
  "a fair price" (Challenger, 34 markets).

The logger already handles this correctly, since it excludes only non-yes/no results. Only the prereg's wording is wrong, so this needs a
dated addendum for clarity, not a rule change. Retirement risk is real cost to the favourite side and is correctly inside the test.

## 5. Limits
- One prospective snapshot at 6 PM PT, n = 19, mostly ITF women. Not at each match's T-6h.
- Prints are a lower bound on depth.
- No WTA data (off-season), and Challenger n = 1.
- To tie depth to the scored legs, run `sweep21_tennis_depth_snapshot.py` at each 5 AM and 5 PM PT logger run. It takes about 5 min and
  makes about 330 GETs. Then key rows to events in tennis_heavyfav_legs.jsonl.
