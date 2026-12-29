# Exp 14: IDEA-2026-11-29-34, wait until T-60 and skip legs whose price fell (PAPER ONLY)

- Script: `exp14_idea34_delay.py`. Results: `exp14_idea34_results.json`. Every number below comes from that JSON.
- Universe: the same 6,861 legs as Exp 12. These are favourite legs with de-vig .70–.80 from Nov 6–27, taken from `exp12_cache/exp12_legs.json`.
- No orders, RFQs or resting bids were placed. No HTTP calls were made; the cache was reused.

## Verdict: KILL (moderate–high confidence)

**Strongest counterargument first.** In the early half the skip signal was real. Legs skipped at T-60 with the 2¢ rule then hit **2.97 pts below** their snapshot ask (CI [−5.43, −0.70], n=1,376). In the full window the figure is −2.36 [−4.22, −0.47]. So falling prices do carry some information. The strategy still did not help, for two reasons. Paying up on the legs you keep (+0.6 to +0.8¢ on average) cancels the losses you avoid. And in the late half the signal disappeared.

In the late half, the primary B−A is **−0.15 pts with CI [−0.98, +0.67]**. The kill condition (the late B−A CI includes 0) is met. Two of the three pass conditions fail.

Other points that cut against waiting:
- PLAYBOOK C4.3 already refuted following steam and drift.
- Only 55% of late-half legs had any print by T-60.
- The Nov 25 standing order is to bet early at the earliest good price. **Even a paper pass would have conflicted with that order and would not have changed live construction.**

## Definitions (frozen in the script docstring before any B−A was computed)
- **Window:** prints with snapshot < ts ≤ T, where T = game_start − k minutes and k is 120, 60 or 30. Our price is yp for a YES leg and np for a NO leg. A seller of our contract is a taker of the opposite side.
- **(i) Last-print rule:** the last print of our side in the window is ≤ ask − threshold.
- **(ii) Flow rule:** NS = (Cs − Cb)/(Cs + Cb) ≥ 0.5, i.e. at least 75% of contracts were seller-initiated, **and** the contract-weighted VWAP of our side over the window is ≤ ask − threshold.
- **Primary skip:** (i) OR (ii), with a 2¢ threshold. The 3¢ threshold is a variant. Rule (i) alone and rule (ii) alone are secondary ablations.
- **Secondary reference:** the same rules measured against the snapshot mid instead of the ask. With a median 3¢ spread, an ordinary print at the bid is already ≥ 2¢ below the ask.
- **Legs with no print by T:** never skipped; they are bought at the snapshot ask.
- **B buy price (primary):** last print + 0.5 × snapshot spread, which can be below the ask. The variant `floor_ask` uses max(ask, that price). Prices are capped at 0.99.
- **P&L:** hit − price, with no fees (both arms are takers).
- **B−A:** computed per offered leg, with skipped legs scoring 0.

## Primary table (T-60, 2¢, ask reference, conservative price)
Game-clustered CIs, 2,000 draws; night CIs where noted. Units are pts (1 pt = $0.01 per $1 contract).

| half | n (games) | % bought / skipped | % with any print by T | B−A [game CI] (night CI) | skipped: n, hit − snapshot ask [CI] | bought: hit − B price [CI] | B price − ask | A P&L [CI] |
|---|---|---|---|---|---|---|---|---|
| **late Nov 21–27** | 2,625 (104) | 75.1 / 24.9 | 55.2 | **−0.15 [−0.98, +0.67]** (night [−0.80, +0.42]) | 654, −1.07 [−4.44, +2.05] | −1.31 [−3.49, +0.79] | +0.56¢ | −0.83 [−2.60, +0.89] |
| early ≤ Nov 20 | 4,236 (157) | 67.5 / 32.5 | 65.2 | +0.44 [−0.33, +1.20] | 1,376, **−2.97 [−5.43, −0.70]** | −1.71 [−3.28, −0.25] | +0.79¢ | −1.59 [−2.70, −0.55] |
| full | 6,861 (261) | 70.4 / 29.6 | 61.4 | +0.21 [−0.35, +0.79] | 2,030, −2.36 [−4.22, −0.47] | −1.55 [−2.82, −0.36] | +0.69¢ | −1.30 [−2.28, −0.33] |

Pass bar on the late half:

| condition | result |
|---|---|
| B−A ≥ +1 pt with CI > 0 | **FAIL** |
| skipped legs hit ≥ 2 pts below the ask (−1.07) | **FAIL** |
| ≥ 60% of legs still bought (75.1%) | pass |
| Kill condition (late CI includes 0) | **MET** |

Late-half B−A by sport (secondary): NBA −0.46 (n=2,064), NFL +0.74 (n=310), NHL +1.25 (n=251). No CIs were computed for these subsets.

## Variants, late half (none of these can rescue a failed primary)

| variant | % bought | B−A [game CI] | skipped hit − ask [CI] |
|---|---|---|---|
| T-120, 2¢ | 80.6 | −0.28 [−1.01, +0.47] | −0.25 [−3.96, +3.23] |
| T-30, 2¢ | 71.6 | −0.26 [−1.14, +0.60] | −0.83 [−3.89, +2.14] |
| T-60, 3¢ | 84.7 | −0.29 [−0.96, +0.34]; night CI [−0.40, −0.17], i.e. *worse* than A | −0.48 [−4.75, +3.54] |
| T-60, 2¢, floor_ask price | 75.1 | −0.17 [−1.00, +0.65] | −1.07 |
| T-60, 2¢, last-print only | 75.5 | −0.14 [−0.98, +0.70] | −1.17 [−4.68, +2.12] |
| T-60, 2¢, flow only | 85.5 | +0.08 [−0.55, +0.72] | −2.25 [−6.84, +2.08] |
| T-60, mid reference, 2¢, flow only (best of all 24 late T-60 cells) | 93.8 | +0.25 [−0.20, +0.74] | −6.73 [−14.10, +0.51] |

All 24 late-half T-60 cells (thresholds × rules × prices × references) have a B−A CI that includes 0. The largest point estimate is +0.25 pts.

## Effect on real bet construction
**None.** Keep betting early (standing order of Nov 25).
