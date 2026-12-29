The strongest counterargument is decisive: the only eligible side was indoors, where the wind factor was zero. **This round did not test whether wind or kicker sensitivity improves predictions.** The selected, already-seen contract and retrospective weather cannot establish a betting edge. Verdict: the diagnostic is complete, the original hypothesis remains untested, and nothing was promoted. Confidence is **high** in the checked counts and arithmetic; confidence in the wind effect is **unknown**.

The [preregistered protocol](PREREG.md) was committed as `88d9606b0` before extracting outcomes or features. It paired recorded model probabilities, Kalshi leg asks and settlements on previously graded NFL team-total sides, then required numeric recorded wind for outdoor games and at least three earlier team field-goal attempts in windy outdoor games. It used a team-history proxy, not confirmed kicker identity, and recorded game-day wind rather than a prequote forecast. The asks are recorded leg asks, not verified individual fills.

Of **15** distinct eligible-source sides, **14** were excluded because their outdoor games lacked the numeric wind field. The remaining **1 exposed comparison** was an indoor side, from **1 game and 1 game date**, and hit. It had four qualifying prior team kicks, three made, but its indoor factor was zero. Thus the fixed candidate equaled the recorded model on the only scored side; there were **0 observations with a nonzero wind factor**. No coefficient was fitted and no factor comparison or useful interval exists.

| Forecast | Probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model and zero-factor candidate | 0.972 | 0.000784 | 0.02839947 |
| Recorded Kalshi ask | 0.970 | 0.000900 | 0.03045921 |

The model and candidate each had model-minus-ask Brier **−0.000116** and log loss **−0.00205973** on that one winning side. This arithmetic is not evidence that either beats the market. The **1 exposed comparison is reused**, not held-out OOS; there were **0 new held-out OOS comparisons** and **0 timed live-ask comparisons**.

[Analysis](analyze.py), [side-level record](rows.jsonl), and [results](results.json) preserve the filters, history keys, source hashes and scores. A separate [verification](verify.py) checked the selected records, game mappings, missing numeric wind, prior kick keys and score arithmetic; its [output](verification.json) records the checks. It did not independently authenticate the original leg ask, player identity, weather observation time or historical data receipt time.

CURRENT 6 remains OPEN / WAITING: its grade-file SHA-256 `5c9318ba835c830c894798a75aa2a7e9d1d66c23bfd9964041904247800f15f1` matches round 192. CURRENT 9 remains OPEN / WAITING: the checked local filename patterns did not identify the owned unioned historical-tier ledger and pass-test artifact. CURRENT 4 remains BLOCKED under the later queue directive. The required reliability and clock-paper reports already exist. No Nov 29 live-ticket settlement was opened for this test.

The archive has weather-description text even where the numeric wind field is missing, but this round did not parse it: substituting it after scoring would change the frozen rule. A useful next step is to validate any text-derived wind separately, establish its timing, and obtain actual prequote forecasts and kicker identity before drawing conclusions. No bets, orders, RFQs, spending, Firecrawl calls, live-database writes, production changes or promotions occurred.

VERDICT_SUMMARY: DONE with 1 reused exposed real-Kalshi model-versus-ask comparison across 1 game and 1 game date, 0 nonzero wind-factor observations, 0 new held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
