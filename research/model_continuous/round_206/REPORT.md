The strongest counterargument is decisive: three selected sides from one date cannot show that empty-net behavior predicts a moneyline, let alone that a coach creates an edge. The measured feature is a team-level record of late goalie-absent event appearances, not a coach-specific pull rate or a measure of opportunities to pull. **Verdict: no promotion; confidence high in the checked arithmetic, unknown in the effect.**

The [protocol](PREREG.md) was committed as `947da63b3` before this test. SCH-P10 concerns NHL coaching and puck lines. This diagnostic instead uses NHL moneylines, a market explicitly left uncovered in the [game-line backfill](../../gameline_backfill_2026-11-28/REPORT.md). It tests two arbitrarily chosen, opposite-signed small adjustments to recorded probabilities, without fitting or selecting either for use. The three qualifying sides were already seen and are **exposed**, not held-out OOS. Each has a recorded Kalshi leg ask and settlement, not an independently timed, sized or individually executed quote.

There were **21 pre-November 29 source rows**; **18 lacked a model probability**, and some of those also lacked ask or result. The remaining **3 distinct sides** mapped to **3 games on 1 game date**, October 29; **2 hit**. Each team's feature uses only earlier completed games with at least 10 valid situation-code events in the final five minutes of regulation. The 3 subjects had 8–11 eligible earlier games; their opponents had 8–9. The subject-minus-opponent smoothed feature ranged from **−0.23333 to +0.04895**. Historical scores in the play-by-play extract are null, so the metric does not restrict the goalie absence to a trailing team; delayed penalties, sparse or stale event states, and later data receipt can also distort it. It neither verifies coach identity nor measures a causal coaching decision.

| Forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.65973 | 0.20365 | 0.59530 |
| Recorded Kalshi ask | 0.68000 | 0.20300 | 0.59266 |
| Fixed +0.05 sensitivity | 0.65408 | 0.20891 | 0.60714 |
| Fixed −0.05 sensitivity | 0.66538 | 0.19852 | 0.58362 |

The positive sensitivity minus model was **+0.00527 Brier and +0.01184 log loss**, and minus ask was **+0.00591 and +0.01448**. The negative sensitivity minus model was **−0.00513 and −0.01168**, and minus ask was **−0.00448 and −0.00904**. Opposite signs on three exposed games do not identify a direction. As preregistered, no interval or significance claim is reported with fewer than 10 games. No fee, fill or executable return is inferred.

[Rows and prior-game histories](rows.jsonl), [analysis](analyze.py), and [results with source hashes](results.json) retain the calculations. Independent [verification](verify.py) reconstructed all **55 team-game history records**, checked the target mappings, prior-date cutoff, quote and outcome joins, and recomputed features and scores; its [output](verification.json) records the checks. It does not authenticate source receipt times or goalie states.

CURRENT 6 remains OPEN / WAITING because its grade-file SHA-256, `5c9318ba835c830c894798a75aa2a7e9d1d66c23bfd9964041904247800f15f1`, matches round 192. CURRENT 9 remains OPEN / WAITING: the checked local file-name patterns did not identify an owned unioned historical-tier ledger and pass-test artifact. CURRENT 4 remains BLOCKED by the later queue directive. The earlier printed reliability and clock-paper reports already exist. No Nov 29 live-ticket settlement was used to fit or choose a rule. No Firecrawl use, bets, orders, RFQs, spending, live database writes, production changes or promotion occurred.

Next, leave the original coach/puck-line claim open. An actual test needs verified coach continuity and prequote information, score-aware opportunities and goalie-pull timing, then a separately frozen cohort with timed sized exact-side asks, settlements, fees, and game/date dependence. This round provides no evidence of a deployable factor.

VERDICT_SUMMARY: DONE with 3 reused exposed real-Kalshi model-versus-ask comparisons across 3 games and 1 game date, 0 new held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
