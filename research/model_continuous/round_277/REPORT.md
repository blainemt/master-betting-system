The strongest counterargument is that neither one new NBA game nor 31 prospectively priced CBB games can establish a betting edge. NBA strikes and opposite sides share outcomes, the CBB sample covers one night, and recorded asks do not prove fills. **Verdict: keep both paper rules unchanged; no evidence supports promotion. Confidence: high in the verified counts and arithmetic, low in generalizing the results.**

The [protocol](PREREG.md) was committed as `6d4a6ddb3` before the new outcomes were read. CURRENT 6 added **48 exposed real-Kalshi side comparisons across one NBA game**, all game totals on December 1 Pacific. All **7,636** previously scored sides were retained, with **0 changed and 0 missing**. On these new sides model versus ask Brier was **0.24237 versus 0.35384**, and log loss was **0.67135 versus 0.99911**. Model minus ask was **−0.11147 Brier** and **−0.32776 log loss**; a one-game interval is unavailable. Of the **12** new sides with model p in [70%, 90%), **7 hit**, mean model p **0.79488** and mean ask **0.80500**. There were **0** new sides at p ≥95%. These are game lines, not player props; the source and prior research have been exposed.

The later chronological slice totals **4,216 exposed sides across 21 games and 4 Pacific dates**. Model versus ask Brier was **0.14763 versus 0.15477**, and log loss **0.45498 versus 0.47083**. Model-minus-ask Brier was **−0.00715**, 95% whole-game interval **[−0.03018, +0.01690]**; log loss **−0.01585**, interval **[−0.07372, +0.04440]**. Date-cluster intervals were **[−0.03143, +0.00717]** and **[−0.07237, +0.02283]**, respectively, based on only four dates. The bootstrap uses 10,000 draws, seed 192. Both-sided means of p and outcome are mechanically 0.5.

| Later-slice model p | Sides | Games / dates | Hits | Mean p | Hit rate | Mean ask |
|---|---:|---:|---:|---:|---:|---:|
| 0–10% | 426 | 21 / 4 | 16 | 0.05834 | 0.03756 | 0.09272 |
| 10–30% | 890 | 21 / 4 | 133 | 0.19809 | 0.14944 | 0.21712 |
| 30–50% | 791 | 21 / 4 | 304 | 0.40013 | 0.38432 | 0.41522 |
| 50–70% | 793 | 21 / 4 | 488 | 0.59962 | 0.61538 | 0.59971 |
| 70–80% | 433 | 21 / 4 | 346 | 0.75052 | 0.79908 | 0.75330 |
| 80–90% | 457 | 21 / 4 | 411 | 0.85059 | 0.89934 | 0.84501 |
| 90–95% | 264 | 21 / 4 | 251 | 0.92558 | 0.95076 | 0.91436 |
| 95–100% | 162 | 20 / 4 | 159 | 0.96788 | 0.98148 | 0.94895 |
| 70–90% combined | 890 | 21 / 4 | 757 | 0.80191 | 0.85056 | 0.80039 |

The combined bucket overlaps its component buckets. The earlier training slice contains **17 games**, below the frozen **30-game** minimum, so no shrinkage candidate was fitted. The [source manifest](source_manifest.json), [analysis](analyze.py), saved cohort and [independent verifier](verify.py) reproduce **7,684 eligible sides**, including **1,224 invalid sides excluded**; [verification output](verification.json) records the checks. The snapshot contains **4,896 forecasts**, **4,454 grades**, **442 forecast-only tickers**, **0 grade-only tickers**, and **0 duplicate forecast or grade tickers**. Schedule and receipt timestamps and native contract semantics were not independently authenticated. The chronological slice is an exposed diagnostic, not held-out OOS.

CURRENT 13's permitted poll at **9:36:46 PM Pacific** added **1 prospective priced CBB game** and **0 unpriced games**, preserving all **41** previous scores. The frozen UCLA home-winner side hit, with model p **0.88969** and recorded ask **0.86**. Two additional candidates failed away-identity verification and one failed home-identity verification; none was scored. The new game is prospective to the December 1 freeze, not the separate November 29 holdout.

| December 1 frozen CBB cohort | Games | Hits | Mean model p | Mean ask | Hit minus p | Model minus ask Brier | Model minus ask log loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| Priced, all | 31 | 16 | 0.63512 | 0.67903 | −0.11899 | −0.01127 | −0.02157 |
| Priced, below 70% | 17 | 4 | 0.45390 | 0.52529 | −0.21861 | −0.01671 | −0.02933 |
| Priced, 70–90% | 9 | 7 | 0.79552 | 0.80111 | −0.01774 | −0.00841 | −0.03031 |
| Priced, above 90% | 5 | 5 | 0.96254 | 0.98200 | +0.03746 | +0.00209 | +0.02057 |
| Unpriced, all | 11 | 10 | 0.96530 | — | −0.05621 | no market comparison | no market comparison |

For the 31 priced games, model and ask Brier were **0.17679 and 0.18805**, and log losses **0.51727 and 0.53884**. The paired 95% whole-game intervals were **[−0.04370, +0.01917]** for Brier and **[−0.09605, +0.04832]** for log loss, 2,000 draws, seed 20261201. One date cannot support date-cluster uncertainty. At one hypothetical contract per game, the fixed fee sensitivity yields **$21.57 cost**, **$16.00 payout**, **−$5.57 profit**, or **−25.82%**; actual fills and fees were not observed. Unpriced games are excluded from market comparisons. The [delta and receipts](delta.json.gz), [independent verification](delta_verification.json), and [cumulative reconciliation](cumulative_verification.json) check the freeze seals, source timestamps, identities, binary settlements, arithmetic and retention. Two existing scorer tests passed. The start-play timestamp is not an independent clock audit.

The November 29 holdout remains BLOCKED by the later queue instruction, with **0 newly qualifying November 29 held-out OOS comparisons**. The [December 1 reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already exists. The frozen clock test remains stopped pending new synchronized timed asks, with **0 timed live-ask comparisons**. No November 29 live-ticket settlements were opened to fit or choose a rule.

Next, score genuinely new eligible NBA grades under the unchanged protocol. Check the remaining December 1 freeze no earlier than **10:06:46 PM Pacific**, requiring a newly final priced game before updating its cumulative score; score the sealed December 2 freeze after settlement and identity verification. Make no promote or kill decision on the CBB freeze until approximately **400 priced games** are pooled. No models or policies were promoted, and no bets, orders, RFQs, spending, Firecrawl calls, production changes or live-database writes occurred.

VERDICT_SUMMARY: DONE with 48 newly scored exposed real-Kalshi comparisons across 1 game, 1 newly scored prospective real-Kalshi comparison across 1 game, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
