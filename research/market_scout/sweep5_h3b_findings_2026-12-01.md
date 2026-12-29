# Market Scout Sweep 5 — H3b re-run: what makers pay for added legs (Dec 1, 2026, ~6:20 PM PT)

Prereg: `prereg_2026-12-01_sweep5_H3b_pairs_addendum.md` (frozen ~6:05 PM PT, before ratios). Parent: H3b in `prereg_2026-12-01_sweep1.md`.
Data: `research/bankroll_scaling/safe_leg_requote_log.jsonl`, 280 lines (mtime Dec 1 5:44 PM PT), read-only. Scripts: `sweep5_h3b_pairs.py` (frozen rule), `sweep5_h3b_tagjoin.py` (post-hoc join, see below). Pair dumps in /workspace/scratch/market_scout_2026-12-01/sweep5/.

## Post-hoc deviation (labeled)
The frozen rule required legs and `quoted_mult` on the same row. Most rounds log legs on an `rfq_variant` row and quotes on a separate `quotes` row with the same `rfq` id. `sweep5_h3b_tagjoin.py` joins them by `rfq` id (≤15 min), keeps the best quote per ticket, and applies the frozen pairing otherwise unchanged. Both versions give the same answer (frozen: n=53, mean m −0.187; joined: n=52, mean −0.189).

## Result
Metric m = (quoted_variant / quoted_base) ÷ Π(1/ask of added legs) − 1. m>0 would mean makers pay more than the added legs' asks imply.

| Set | Pairs | RFQ rounds | Mean m | Median m | Pairs with m>0 | 95% CI (round bootstrap) |
|---|---:|---:|---:|---:|---:|---|
| All nested pairs (added asks 0.53–0.91) | 52 | 4 (2 sessions, Nov 29) | −18.9% | −14.4% | 1 | [−27.7%, −3.8%], **unstable (rounds < 15)** |
| Excluding pairs with a quote ≥ 900× (cap/round-number effects) | 32 | — | −24.5% | — | 0 | — |
| **Primary: all added legs ask ≥ 0.90** | 1 (+3 from the Nov 28 `sets` row, sweep 1) | 1–2 | −8.9% (sets row: quote moved 0.99–1.09× the posted move) | — | — | untestable |

Leg types added: mostly NFL anytime-TD NO and yardage rungs (Nov 29 1 AM round) and NBA props (Nov 29 noon round).

## Reading
1. Every time a leg was added to an otherwise identical ticket, the maker's quote rose by **~14–19% less** than the leg's own ask implies (51 of 52 pairs). On top of each leg's own vig, an added leg costs roughly another 15–20% of fair payout. That agrees with sweep 1 finding 3 (markup grows with leg count).
2. **Net edge after fees:** negative. Adding a sub-90% leg only pays if our model gives that leg at least ~15–20% more relative probability than its ask (e.g. a 0.80 ask leg needs model p ≳ 0.93–0.96). Fees (~2–3% all-in on combos) are on top. **Confidence: low** (only 4 RFQ rounds from two Nov 29 sessions; the prereg needs ≥ 15 rounds to trust a CI).
3. The standing-order claim that adding a 90%+ chalk leg lifts the quote by *more* than its price is **still untested**: one usable chalk pair (−8.9%) plus the Nov 28 set (+8.7% on 3 legs). Not confirmed, not refuted.
4. Dec 1 rounds (`dec01_today_forced` T*, `dec01_hp_forced` H*/V*) can't be scored: the variants are not strict supersets of a base (different leg sets), so no base-vs-variant comparison exists.

## Handoffs
- **Bet Placer:** for the 3–5 safe-leg variants the standing order requires, build each variant as the exact base legs + the added chalk legs (strict superset), RFQ base and variants in the same minute, and log base tag on each variant row. Without that, the safe-leg rule can't be proven or killed.
- **Strategy Lab:** treat each added sub-90% leg as costing ~15–20% of fair payout beyond its ask (low confidence) when choosing leg count; prefer fewer, higher-edge legs to hit a target multiple.
- **Model Researcher:** nothing new this sweep.

## Still open
- H7/H8 (NCAAB, sweep 4 prereg): interim look after Dec 7 PT, confirmation after Dec 14 PT.
- H3b chalk: re-run once ≥ 20 strict-superset chalk pairs exist.
