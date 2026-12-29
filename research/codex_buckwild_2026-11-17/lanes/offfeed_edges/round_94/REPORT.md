# Head coach: a page count is not a player forecast

Round 93 properly rejected four practice-page receipts that did not tie a player to a team, date and status. But it ended without a historical prediction or a priced test. This round drilled the lane's highest-ranked NHL scorer idea at player level. The fixed rink adjustment did not clear its test. Next, acquire complete player histories and genuine pregame participation, scorer-change dates and timestamped native asks; do not tune this same exposed sample until it looks good.

## Verdict: NOT_GO for this fixed player-shot replay

The [preregistration](PREREG.md) was committed as `e019d8477` before the new results. A player's prior sampled shot rate formed the baseline. The challenger also adjusted for the rink, using only prior seasons and correcting for visiting-team shot totals at other rinks. We tested the adjustment and its reverse. A positive gain means better log loss; the 95% intervals resample whole games.

| Shot floor / adjustment | 2024–25 gain | 2025–26 gain [95% game interval] | 2025–26 BY q |
|---|---:|---:|---:|
| 2+ / same | +.001285 | +.000939 [−.002679, +.004365] | 1.000 |
| 2+ / reverse | −.007131 | −.007127 [−.010892, −.003553] | .0074 |
| 3+ / same | −.000488 | −.001249 [−.004729, +.002178] | 1.000 |
| 3+ / reverse | −.005362 | −.005012 [−.008238, −.001874] | .0223 |

The first season has **2,970 visiting-skater appearances in 172 games**, the second **2,678 in 157 games**. At 2+, the adjustment's estimated gain was positive in both seasons but the later interval crosses zero and its adjusted q misses the fixed gate. At 3+, it worsened the point estimate in both seasons. The small q values for the reverse adjustment identify **worse** predictions, not an edge. Eight comparisons ran; BH and BY cover a fixed local family of 12, including four unavailable priced comparisons assigned p=1. This does not account for the much wider adaptive research history. See [all results](results.json) and [code](study.py). A separately written [reconstruction](verification.json) matched all eight counts and point gains using the same source; it did not audit the source, bootstrap intervals or causal interpretation.

In the later season, 2+ actual / baseline / adjusted rates were **41.97% / 49.57% / 48.75%**, with baseline / adjusted log loss **.642995 / .642055** and Brier **.225365 / .224837**. For 3+ they were **21.88% / 26.38% / 25.71%**, log loss **.489773 / .491022**, and Brier **.159601 / .160026**. These forecasts were overconfident on average. Earlier seasons and these evaluation games were already exposed; this is a dated developmental replay, not independent proof. Input games are only samples of schedules, actual participation is selected after the game, and venue labels are not verified scorer assignments or physical buildings. The training source contains **36 and 38 eligible venue labels**, which may include multiple names for one venue. Team tactics, home defense, scorer changes and shared training histories remain confounders; game resampling does not fully capture team, date or rink dependence. Confidence is **high** the rule missed its preregistered gate, and **unknown** that any market edge exists.

No independently frozen pregame probability was joined to a sized, exact-side native ask and final settlement. NHL model-versus-ask log loss, calibration, fee-adjusted paper ROI, and +1¢ stress are **unknown**. No feature was written to a shadow table or promoted. New forward validation requires a separate prospective registration and the normal promotion gate.

## Existing paper tests: not mature

The [read-only local refresh](results/STATUS.md) and [sport-level counts](forward_counts.json) show internally graded / recorded rows: W1 late NFL **0/3**, CFB **0/13**; W1e NFL **0/3**, CFB **0/19**; W1a2 NFL **0/2**, CFB **0/13**; W1m NFL **0/49 rungs in 3 games**, CFB **0/212 in 13 games**; S1L **0/3,480 rungs in 33 games**; S1P **0/26 picks in 15 games**; N1b **0 signals**, with **0** recorded 30-minute follow-ups. These are bookkeeping counts: zero internal grades does not prove a game is unsettled. The generic saved price movement is not authenticated CLV.

The following are **older, overlapping public-settlement reconciliations**, not newly verified fills or independent grades. W1 late under: NFL **2/2**, CFB **9/13**; fee-inclusive-cost ROI **+95.16% / +32.80%**, and +1¢ **+91.42% / +30.30%**, respectively; the CFB 95% game interval was **[−12.88%, +78.12%]**. W1e: NFL **2/2**, CFB **10/19**, older ask-only ROI **+81.97% / −0.64%**, +1¢ **+78.67% / −2.53%**. W1a2: NFL **1/1**, CFB **9/13**, older ask-only ROI **+85.39% / +33.94%**, +1¢ **+81.97% / +31.33%**. W1m: NFL **27/32 rungs in 2 games**, CFB **115/212 rungs in 13 games**, older ask-only ROI **+58.82% / +9.29%**, +1¢ **+55.85% / +7.08%**. Rungs in a game are dependent. Each wind sport still needs 40 eligible windy games and the other frozen conditions.

The older S1L match has **2,611 NBA rungs in 25 games**: adjusted / midpoint log loss **.460480 / .460415**, difference **+.000065 [−.001107, +.001187]**; actual / model / midpoint **42.05% / 41.82% / 41.94%**. Although above 150 raw rungs, eligibility and settlement checks are unresolved, and midpoint is not an executable ask. S1P previously matched **10 wins in 23 picks across 12 games**, saved-ask fee-proxy ROI **−10.70% [−38.67%, +25.30%]**, +1¢ **−12.57%**, model / saved-ask log loss **.61848 / .60004**; 150 eligible legs are required. N1b needs 100 verified signals; N1c needs 60 authenticated goalie-news signals, and there is no verified CLV for either. These earlier numbers overlap previous reports, and later rows have not been reconciled here.

## Parlay readiness and operations

This round built **0** paper 750x+ combinations, obtained **0** maker prices and settled **0/0**. Full-day counts, model joint probability, actual payout haircut and expected value are unknown. Before fees, break-even chance is **0.133333% at 750x** and **0.100000% at 1000x**. Newly independently graded 75–<85% / 85–<95% legs: **0 / 0**. The [scoreboard entry](SCOREBOARD_ENTRY.md) separates the available sports and markets.

[Five ranked ideas and an original falsifiable claim](IDEAS_AND_CLAIM.md) stay local because this round's explicit scope excludes shared catalog, playbook and shadow-table edits. Firecrawl used **0 credits** this round; the live balance was **56,648** at 2:31 PM PT, above the 15,000 floor and subject to concurrent use. The collector was alive and untouched. No bets, orders, RFQs, exchange tickets or pushes; no sealed historical holdout or protected pool was opened. No frozen test, recorder, watchdog, app or real-bet data was altered.
