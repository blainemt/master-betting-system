# Exp 9: IDEA-30 tick-grid replay (quote-only, NO live RFQs)
Run Sun Nov 29 2026 ~2:35 AM PT. Script `exp9_idea30_tick.py`; output `exp9_idea30_results.json`.

## Verdict: NOT SUPPORTED on thin data (n=5 leg-drop pairs; not BLOCKED, but too thin to rule out). Confidence: low (~10%) that same-tick requotes happen often enough at 700x+ to matter.
**Strongest counter:** in 0 of 5 existing leg-drop pairs did the quoted price stay on the same 0.0001 tick, and in 0 of 5 did it move by less than half the fair move. Makers re-price; the grid does not freeze them.

## Data
172 RFQs with leg lists in `c1_rfq_quotes.json` ∪ `rfq_quotes.json`; 81 have both a quote ratio and a posted multiple. Quoted price p = 1/(posted × best_quote_ratio).
Pairs with leg sets differing by 1-3 legs: 5 pure subset drops, 3 overlaps (swap + drop). Identical-leg requote with prices: 1, and it is a broken row (see below).

| short / long | legs | dropped | p_short | p_long | same tick | fair move (posted ratio) | observed move |
|---|---|---|---|---|---|---|---|
| NOV5_X250 / NOV5_X500 | 14/17 | 3 | .0025 | .0015 | no | 1.807 | 1.667 |
| NOV5_X500 / NOV5_X1000 | 17/19 | 2 | .0015 | .0007 | no | 2.819 | 2.143 |
| NOV5_T250V / NOV5_T500V2 | 12/13 | 1 | .0022 | .0015 | no | 1.756 | 1.467 |
| NOV10R2_A62 / B100 | 9/10 | 1 | .0170 | .0094 | no | 1.813 | 1.809 |
| nov21_T6 / T8 | 16/19 | 3 | .1990 | .0740 | no | 1.883 | 2.691 |
3 of 5 pairs had p_long < .002 (where one tick is >=5% of price). Observed moves are 68-100% of the fair move in log terms in 4 of 5 (consistent with markup falling as legs drop), 156% in one.
Overlap pairs (Nov 25 T1/T2/T3, 29-30 legs, p ≈ .011-.014): no same-tick events.

Same-leg re-quote dispersion (ratio only, 14 groups): median max/min ≈ 1.08 (e.g. T250 Nov 27: .227/.340/.345/.352; GL2 Nov 15: .043/.094/.165). Requote noise on identical legs is several %, similar to or larger than one tick at 0.001.

## Nov 29 T1-T4 (confirmed from data/real_kalshi_combos.jsonl)
| ticket | legs | yes_price | quoted_mult | posted_mult (=1/prod live_ask) | filled_pct_of_posted | markup | one tick as % of price |
|---|---|---|---|---|---|---|---|
| T1 | 43 | .0010 | 1000 | 1808.91 | .5528 | 1.809 | 10% |
| T2 | 29 | .0008 | 1250 | 2299.03 | .5437 | 1.839 | 12.5% |
| T3 | 37 | .0010 | 1000 | 2073.87 | .4822 | 2.074 | 10% |
| T4 | 34 | .0010 | 1000 | 2275.74 | .4394 | 2.276 | 10% |
All four markups sit inside the Exp 6 21-40 bucket (median 2.034, IQR 1.179-3.002). n=4; no slope inferred.

## COUNTERFACTUAL (labeled, NOT maker behavior)
Drop the 3 lowest-ask legs (hit/ask unknown until settle, so lowest ask is the proxy for the 3 most price-impactful legs):
- T1 drops .81/.82/.82 → posted price .001015 (tick .0010); same-markup price .001836 (tick .0018); fair move ×1.84.
- T2 drops .73/.74/.74 → .001088 / .002001; ×2.50.
- T3 drops .74/.76/.79 → .001085 / .002251; ×2.25.
- T4 drops .62/.65/.65 → .001677 / .003818; ×3.82.
If the maker kept its markup, the price would move 18-38 ticks, not stay on the same tick. The tick grid only "hides" a dropped leg if makers absorb an ~80%+ fair move, which none of the 5 historical pairs show.

## Broken row (collector join bug; touches Exp 6 input)
`T400` 2026-11-27: `data/real_bets/kalshi_nov27_T400_rfq_declined_2026-11-27.json` is a **36-leg** RFQ (posted 710.6x, best quote ratio 0.261, declined). In `c1_rfq_quotes.json` / `rfq_quotes.json` it carries the **68-leg** tickers and log_posted 11.42 of the later *placed* T400 (receipt: ratio 0.005 vs posted 91,106x; consistent with the fill yes_price 0.0024 = 416.7x). The collector joined legs by tag/legs_file, so the declined row has the wrong legs. Consequences: (1) the only "identical-leg requote" with prices here is an artifact and is ignored; (2) Exp 6 used this row as n=68, ln(posted)=11.42, ratio 0.261 instead of n=36, ln(posted)=6.57 — one mis-specified row in 169; bucket medians barely move but it should be fixed in `rfq_collect.py` and Exp 6 re-run. Other tag-shared rows may have the same problem. Spot check of the 5 subset pairs: leg counts match source `n_legs` for NOV5 X250/X500/X1000 (14/17/19) and Nov 21 T6/T8 (16/19); NOV10R2 B100/A62 fill prices .0094/.0170 match `place.jsonl`. Flagged, not fixed.
