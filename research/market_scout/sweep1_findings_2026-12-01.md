# Market Scout Sweep 1 — Findings

**Written:** Tuesday, December 1, 2026, 3:15 AM PT (America/Los_Angeles)  
**Author:** Kalshi Market Scout  
**Prereg (frozen 2:59 AM PT, before outcome analysis):** `research/market_scout/prereg_2026-12-01_sweep1.md`  
**Inputs:** `research/risk/raw/fills.json` (296 fills), `settlements.json` (271), `orders.json` (149), `typed_tickets.json` (272), `data/real_kalshi_combos.jsonl` (193), `research/bankroll_scaling/safe_leg_requote_log.jsonl` (210), legs files under `data/real_bets/`, official Kalshi fee schedule (July 7, 2026) and fee-rounding docs, plus a *read-only* look at frozen `pm.db` (mtime 2026-10-28). No live writes. No bets.  
**Metric:** net ROI after Kalshi fees. Claims scored against real fills or real asks. Confidence labels follow the prereg table.

This sweep looked for *structural* mispricings (fees, maker combo quotes, book-to-Kalshi gaps, drift), not model calibration. Where the data could not support a test, it is marked untestable rather than guessed.

---

## Ranked findings

### 1. Official taker fee on this account is: round up (fee + position cost) to a centicent

**Net edge:** not an edge by itself; it is the cost function every later number uses.  
**Confidence: high.**  
**Sample:** 282 taker buys and 12 taker sells in `research/risk/raw/fills.json`. Recorded `fee_cost` matches

```
raw = 0.07 × C × P × (1 − P)
fee = ceil_to_centicent(price_paid + raw) − price_paid
```

with **max absolute error $0.00** (exact) on all 294 taker fills. `P` is the traded side’s price in dollars, `C` is contracts (can be fractional). Official sources: https://kalshi.com/fee-schedule and the July 7, 2026 PDF (`fees = round_up(M × 0.07 × C × P × (1−P))`, M=1 by default; “round up such that fee + positionCost is rounded to a centicent”). Rounding docs: https://docs.kalshi.com/getting_started/fee_rounding.

**Caveats / what does *not* match:**

- The repo one-contract helper (`engine/venue.py`, `models/lab/kalshi_alt.fee`) does `ceil_to_cent(0.07×P×(1−P))` *per contract* and then times `C`. That **matches the PDF’s 1-contract table** (21/21 listed prices, e.g. 50¢ → 2¢ fee) but **fails on real combo fills**: mean absolute error ~$11.77, max ~$199, 0 of 282 taker buys within a hundredth of a dollar. Do not use per-contract cent rounding for RFQ combo cost.
- The PDF’s 100-contract table is a mixture of exact formula values and cent-level display rounding (only 9/21 equal the unrounded formula). Trust the formula plus the fill match, not every printed 100-contract cell.
- Two maker fills did not match the taker formula (as expected; combo maker fees are listed at 50% of taker). This account is almost entirely a taker of RFQ quotes (294/296 fills taker).
- Series-specific multipliers were not required for these fills (M=1 fitted). Uncorrelated-NFL combo exceptions were not separately verified.

### 2. Fee drag (mechanical table)

**Confidence: high** (formula identity). After Finding 1, use the 1-contract PDF/cent table for a single contract, and the order-level centicent formula for large `C`.

| Price P | 1-contract fee (PDF table) | 1-contract break-even | 100-contract fee (formula) | 100-contract break-even |
|---:|---:|---:|---:|---:|
| 0.10 | $0.01 | 11¢ | $0.63 | 10.63¢ |
| 0.50 | $0.02 | 52¢ | $1.75 | 51.75¢ |
| 0.90 | $0.01 | 91¢ | $0.63 | 90.63¢ |
| 0.95 | $0.01 | 96¢ | $0.33 | 95.33¢ |
| 0.99 | $0.01 | **$1.00** | $0.07 | 99.07¢ |

A one-contract taker at 99¢ pays a 1¢ fee and has **zero** residual after fees. At 95¢ a one-contract taker needs a 96% hit rate. Large size shrinks the *per-contract* fee toward the raw 0.07×P×(1−P) curve (max 1.75% of notional at 50¢). Combo tickets in this account are large-`C`, low-`P` orders: e.g. 454.54 contracts at 0.20¢ paid $0.06352 of fee on $0.90908 of premium (~7% of premium), which the order-level formula hits exactly. All-in multiple is `C / (C×P + fee)`, not `1/P`.

### 3. Makers charge more than the product of leg asks, and the gap grows with leg count

**What was measured:** on filled combo tickets where both the fill yes price and a product-of-asks (`prod_ask` from jsonl or computed from legs) exist, `fill_yes / prod_ask`. Prereg threshold for “markup” was fill yes > prod_ask × 1.10. Also `quoted_mult / posted_mult` when both exist.

**Median fill / prod_ask (real fills):**

| Legs | n with both prices | Median fill / prod_ask | Median quoted / posted | Realized n (all tickets in bin) | Wins | ROI after fees |
|---|---:|---:|---:|---:|---:|---:|
| 2–9 | 8 | 1.05× | 0.95 | 10 | 1 | −43% (CI unstable, n=10) |
| 10–19 | 14 | 1.21× | 0.85 | 54 | 2 | −63% (CI −100% to +11%) |
| 20–29 | 23 | 1.44× | 0.70 | 37 | 3 | −43% (CI −83% to −17%) |
| 30–39 | 14 | 2.11× | 0.47 | 26 | 0 | −100% |
| 40–49 | 10 | 2.36× | 0.43 | 19 | 0 | −100% |
| 50+ | 10 | 5.97× | 0.26 | 14 | 0 | −100% (CI unstable, n=14) |

On 20 of 20 forty-plus tickets with both numbers, fill was more than 10% worse than the product of asks. Median on that 20 was **3.43×**; a few same-slate 68–96 leg prop piles were 100×–1800× (the 1852× case is a 96-leg player-prop ticket, 10 legs in one game, prod_ask 4.3e−7 vs fill 0.0008 — the *product* is arithmetically plausible for ~96 soft props, so the ratio is a real maker premium, not an obvious unit bug).

**Confidence: medium** for the *direction and the climb with n_legs* (n≥20 tickets with ratios in the 20–29 bin; both chronological halves of the 40+ set show markup; the step-up across bins is monotonic on medians). **Not confirmed as “makers are leaving a tradable gift.”** A stack with many legs from the same game *should* price above the independent product. 22 of 33 forty-plus tickets had at least two legs in the same game; median *max legs in one game* was **10**. The markup can be correlation / uncertainty premium, shade, or both. This sweep cannot split those (see untestable H3c-3/4).

**Net edge after fees on the tickets themselves** is negative in every bin, but that is not the same as proving the markup caused the losses (Finding 4).

### 4. 40+ leg alt parlays really did go 0-for-N, but that record is not evidence that makers or correlation “broke” a fair ticket

**Recount (independent of the risk report, then compared):**

- Risk-report type `40plus_leg_alt_parlays`: **0-for-28**, $60.58 staked, **−$60.58** after fees, ROI **−100%**. Matches `research/risk/RISK_REPORT.md` and `type_summary.json` exactly.
- Five more tickets sitting in `other_parlays_leg_count_unknown` have legs files / sizes of 43, 45, 49, 55, and 43 (Oct 21–Nov 29). They also all lost (+$10.00 staked among them, including one $4.90 Oct 21 ticket). Combined **0-for-33**, $70.56 staked, **−$70.56**.

**Why this does not pin the blame on makers or on correlation:**

- At the *fill* yes price, expected wins on the 28 is **0.0986**; on the 33 is **0.1038**. Observing 0 wins is the usual outcome (about a 90% chance of zero if those fill prices were true joints). The 0-for-N record is what a set of lottery tickets looks like.
- At the *product of asks*, expected wins are even smaller (0.024 on the 15/28 that have prod_ask; 0.026 on 20/33). The board already implied a long shot *before* maker markup.
- Chronological split of the 33: first half 0-for-16 (exp 0.055), second half 0-for-17 (exp 0.049). Same sign, still unsurprising.
- No 40+ ticket had a non-zero settlement payout (no observed DNP/scalar salvage on this set). One *other* historical combo in the 271 settlements *did* settle scalar: ticker ending `QOQU5M375`, `market_result=scalar`, `value=90`, revenue 441 cents on 4.91 contracts ≈ 0.90 × 4.91, consistent with official product-of-leg-values settlement.

**Official void/DNP rule (Kalshi Help Center, Combos, fetched 2026-12-01, https://help.kalshi.com/en/articles/13823820-combos):** a combo is not refunded when a leg is voided or a player DNP’s. The combo pays the *product* of each leg’s settlement value. A $0 leg zeroes the ticket immediately. A DNP generally settles at the underlying market’s last fair price (a number between $0 and $1), and that factor multiplies the payout (example they give: $0.70 × $1 × $1 = $0.70 per contract). Once a combo is filled it cannot be cancelled by the user.

**Confidence: high** that the 0-for-28 (and 0-for-33) recount and the “expected wins at fill ≪ 1” statement are right. **Low / not confirmed** as “the problem is maker pricing” or “the problem is correlation.” Both may be making the *payout* worse (Finding 3) and the *joint* worse than independence, but they are not why a set with ~0.10 expected wins went 0-for-N.

### 5. Adding 90%+ “safe” legs: only one clean base-vs-variant quote set in the log

`safe_leg_requote_log.jsonl` has 210 rows, but only **one** record (`nov28_scan_2210_place`, Nov 28, 2026, 10:05:58 PM PT) has an explicit base-plus-variants `sets` block with quoted and posted multiples.

On that 4-leg base (quoted 1.3055×):

| Variant | Added legs | Quoted multiple / base | Posted multiple / base | Quote move / posted move |
|---|---|---:|---:|---:|
| +LONG | 1 | 1.093× | 1.099× | 0.994 |
| +LONG+OKST | 2 | 1.264× | 1.208× | 1.047 |
| +LONG+OKST+RICE | 3 | 1.443× | 1.327× | 1.087 |

Adding three chalk legs moved the *quote* 8.7% more than the posted/ask product. That is in the same direction as the standing-order anecdote (a ~92% leg lifting the quote by more than 1.07×), but **n=3 comparisons from one ticket**. Prereg confirmation needed n≥40 (high) or n≥20 (medium).

Other requote rows carry `pct_of_posted` by n_legs (e.g. 40–49 median 36.5% of posted, n=49 quotes; 50+ median 39.3%, n=44) but they are not paired base-vs-variant tests, so they cannot confirm H3b.

**Confidence: low.** Untestable as a repeatable edge until Bet Placer logs every base-vs-safe-leg variant in the same `sets` shape.

---

## What could not be tested

**H1 — fee-adjusted favorite-longshot bias by sport and price bucket, market-wide.** Untestable in this sweep.

- `odds_hist.db` has no Kalshi prices (props at books only, and only through 2026-10-21).
- `game_lines.db` has no Kalshi prices (DraftKings / nflverse / ESPN game lines).
- `master.db` `quotes` almost certainly contains books including Pinnacle (code paths use `book='Pinnacle'`), but it is a live 14GB file. A full-table grouping was not run on the shared box (prereg §6). Index-only presence of Kalshi as a `book` was not confirmed without a scan.
- Frozen `pm.db` has ~158,748 settled Kalshi markets, but price candles for only **1,342 moneyline/outcome** markets (NBA 496, NFL 120, NHL 726), none for spreads, totals, alts, or props (NBA props in `pm_markets`: 45 settled, essentially no prices). `game_start` is filled on 22 of those priced markets. `close_time` is not a reliable tip: some markets close near tip, others expire after the game. Stored `yes_ask` appears to be **dollars/100** (two sides sum to ~0.01). A first pass that ignored those two facts produced a fake ~2,500% ROI and was **invalidated** (`sweep1_pm_flb_results.json` is an invalidation note, not a result). Candle dump remains at `/workspace/scratch/market_scout_2026-12-01/pm_kalshi_slim.db` for a later tip-joined, unit-corrected run.

**H2 — Kalshi vs devigged Pinnacle / books on alt spreads and totals.** Untestable in this sweep.

- `odds_hist.db`: player props only; books are BetMGM, DraftKings, BetOnline, William Hill US, FanDuel, Bovada, etc. **No Pinnacle, no Dabble, no Kalshi, no game lines.** Stale after 2026-10-21.
- `game_lines.db`: main ML/spread/total only, **DraftKings and nflverse**, no alts, no Pinnacle, no Kalshi. NBA/NHL from 2026-10-21 through 2026-12-01; NFL historical through 2026-11-30.
- A Pinnacle-to-Kalshi alt-line join has to come from `master.db` quotes (and/or snapshots) after a subset copy. That is the Codex handoff.

**H3c(3)–(4) — which leg types miss vs their Kalshi ask, and whether misses cluster beyond independence.** Untestable here. Legs files almost never carry a settlement `result` (0 of the 33 forty-plus tickets had a usable per-leg result). Jsonl `leg_hits` strings are counts of resolved-at-settle, not per-leg outcomes. Cannot say whether props, ATD NOs, or game lines are the structural leak, and cannot measure correlation vs the product of *empirical* hit rates.

**H4 — time-to-tip drift.** Untestable until official (or well-calibrated) tip times are joined to unit-corrected Kalshi asks. News-staleness after injury items was not tested (`news_log` / `news_lag` join not attempted).

**H5 — thin books / wide spreads as a tradable edge.** Only descriptive raw bid/ask exist in some legs files and in the (unit-suspect) pm candles. Not scored.

**Selected-sample caveat:** Findings 3–5 are about *our* RFQs and fills, not the whole Kalshi board. They can guide how we get filled. They cannot be called a market-wide favorite-longshot bias.

---

## Handoff notes

### Strategy Lab

- Treat “0-for-28 on 40+ legs” as a lottery-ticket base rate (expected wins ~0.10 at the fill), not as a failed independence test. If you want a test of *correlation vs maker shade*, preregister a comparison of fill/prod_ask on **one-leg-per-game** tickets vs **same-game stacks**, same n_legs, same average ask, scored only on future RFQs.
- Do not promote a rule from the single Nov 28 safe-leg requote set (n=3). If you test “adding a 90%+ leg improves quoted / posted,” use the structured log Bet Placer should already be writing.
- The 20–29 leg bin is the only mid-length slice whose ROI CI excludes 0 *and* whose expected wins at fill were not already near zero (3 wins vs 1.74 expected, still −43% ROI). That dollar loss can be fees, markup, and mix of stake sizes; it is not, by itself, a new strategy. Any follow-up needs a prereg and a holdout after this file.

### Bet Placer

- **Price every combo against the product of executable asks, after the order-level fee in Finding 1.** All-in cost = `C×P + ceil_centicent(C×P + 0.07×C×P×(1−P)) − C×P`. Reject or reroute tickets where `fill_yes / prod_ask` is in the 2×–6× range (typical of 30–50+ legs in this sample) unless the point of the ticket is a lottery with EV computed at the *fill*, not at the product of asks.
- **Do not use `engine/venue.py` / `kalshi_alt.fee` times C for combo RFQ all-in math.** It overstates combo fees by a lot.
- Big 40+ stacks in this sample had a median of 10 legs in a single game. If the goal is to get paid closer to the board product, cap same-game legs hard (one per game is the clean test).
- Keep writing `sets` (base plus 3–5 90%+ variants) to `safe_leg_requote_log.jsonl` on every RFQ. The standing order is not yet empirically confirmed; the log is too thin.
- Model EV at fill must stay ≥ 1.0 for big tickets (already in the risk checklist). A 40+ ticket with fill-implied p ≈ 0.001–0.005 cannot clear that bar unless the model joint is even more optimistic — and this sample’s fill-implied expected wins were 0.10 across 33 tickets.
- Void/DNP: a scratched leg will *not* refund the ticket; it will multiply payout by a fair-price factor. Do not assume sportsbook-style void-and-reprice.

### Model Researcher

- Market-wide “does our model beat the Kalshi ask?” still needs a clean pregame ask with tip time and correct units. Do not use the invalidated pm.db close-time pass. The Codex handoff below is the extract to wait for (or to do) before claiming Brier/log-loss vs ask on moneylines, and the current `pm.db` has almost no prop/spread/total quotes anyway.
- This sweep did **not** produce a new coefficient. It did show that 40+ ticket failure is not, first, a model-miss mystery: the fill already said these should almost never hit. Per-leg hit rate vs ask, especially player-prop floors vs alt game lines, is still the open question (standing Nov 30 coaching). That needs leg-level settlements, which are not in the legs files.

### Codex Manager (job spec)

See `research/market_scout/codex_handoff_sweep1.md`. Short version: copy subsets of `master.db` quotes (Kalshi + Pinnacle + other two-way books) and any `snapshots.db` Kalshi offer/ladder tables to `/workspace/scratch`, *do not scan the live 14GB/31GB files in place*. Join official tip times. Fix pm.db ask units (×100) and take the last quote ≥2 minutes before *tip*, not before `close_time`. Then run prereg H1 (FLB by sport × bucket × market type) and H2 (devigged book vs Kalshi ask on alt and main spreads/totals, settled net ROI after the fee in Finding 1). Separately, grade legs of the 33 forty-plus tickets against settlements for H3c(3)–(4).

---

## Scripts and artifacts

| Path | What |
|---|---|
| `research/market_scout/prereg_2026-12-01_sweep1.md` | Frozen hypotheses, metrics, thresholds |
| `research/market_scout/sweep1_analyze.py` | Fee verification, H0, H3 from fills/jsonl/requote |
| `research/market_scout/sweep1_results.json` | Numbers behind Findings 1–5 |
| `research/market_scout/sweep1_pm_flb.py` | pm.db extract helper; first analysis pass **invalid** |
| `research/market_scout/sweep1_pm_flb_results.json` | Invalidation note only |
| `research/market_scout/codex_handoff_sweep1.md` | Job spec for H1/H2/H4 and leg grading |
| `/workspace/scratch/market_scout_2026-12-01/` | Working copies and the slim pm candle db (not committed) |
