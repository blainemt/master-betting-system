# Bet Placer's CBB rule lets "calibrated p" count as an edge source, but calibrated p is the number that failed

Pass 115, Dec 10 2026, 1:23 AM PT. Blindspots.

## Claim
research/bankroll_scaling/CHECKLIST.md line 20 (coaching, 33c02f995, Dec 9 6:28 PM PT) says this for the next wave: "each CBB alt-spread NO leg needs a non-raw edge source (calibrated p, book devig, or a pass-106 haircut) recorded in the receipt, or it is skipped." That rule does not exclude DEC09A's legs. Per BUG-026, every DEC09A CBB leg already carried a calibrated, market-anchored p_cal (cal_source cbb_reliability_regular) as its model_p, not a raw p. A rebuild of DEC09A would pass the new rule unchanged. Tonight's evidence says that calibrated p is exactly the number with no edge:
- The nightly deep pass (096baabfe, research/model_continuous/nightly_2026-12-10/REPORT.md) uses last pre-tip quotes with Holm correction over 32 tests. The served CBB tracker p is **worse than the ask** on spreads (log loss +0.0346 [+0.0178, +0.0545], Holm p .046; Brier +0.0095 [+0.0039, +0.0160], 2,366 sides / 283 games) and on moneylines (Brier +0.0197, Holm p .036).
- CALIBRATION_PREREG_V3 (87121901d) freezes q = ask + w*(p - ask) with **w = 0.01 for CBB spreads** and 0.00 for moneylines. The fitted calibration puts CBB spread legs at the ask, and the model's gap over the ask is fitted to zero.
- This agrees with pass 106 (within-bin adverse selection), pass 111 (gate09 subset +2.88pp above the ladder on 12 of 12 legs), pass 112 (p > ask legs: hit - p -4.91pp), and Exp 277 (-3.01c in the .85-.95 NO band).

## Evidence
- CHECKLIST.md:20, quoted above.
- research/live_snipe/dec09_hp/placed_DEC09A.json: all 7 legs have cal_source cbb_reliability_regular and cal_applied True. 4 of them have cal_mkt_anchored True or False with p_cal_preanchor present. So each leg would log a "calibrated p" edge source.
- There is no dec10 placer folder yet (research/live_snipe has dec09_hp as newest), so nothing has been placed under the loophole. The next wave copies dec09_hp, per BUG-026's note.

## Money at stake
The next Bet Placer wave and every wave after it. CBB alt-spread NO is the largest source of legs that clear "p > ask". At ask .85-.95, about -2c to -3c per leg before fees (Exp 277, pass 112) on a 7-12 leg ticket costs about 15-30% of the ticket's fair value. That is $1 per ticket now, and it scales with stakes. Confidence: **high** that the rule doesn't exclude the failing source (it's plain text, and the receipts show the labels). **Moderate-high** that CBB calibrated p has no edge over the ask (Holm-significant on spreads and moneylines, 7 exposed dates).

## Concrete test
1. Bet Placer: change the rule to "a CBB spread or moneyline leg counts as edge only if the V3 frozen q (ask + w*(p_cal - ask), w from frozen_refits_v3.json) exceeds ask + fee." With w = 0.01 no leg clears, so CBB spread and moneyline legs go in only as fair-priced fillers with zero edge credited, or not at all. CBB totals (w 0.19) are allowed the same way.
2. The receipt check on the first dec10 ticket: every CBB leg logs v3_q and v3_w. Any CBB leg whose edge field is p_cal - ask is a FAIL.
3. Coaching: rewrite CHECKLIST line 20 so "calibrated p" means the V3 q, not cbb_reliability p_cal.

## Responsible
Bet Placer (gate and receipt) and the Coaching / Chief of Staff relay that owns CHECKLIST line 20. Model Researcher owns V3. This is not a code defect until a dec10 builder exists. If that builder computes edge from p_cal, it goes to Bugs.
