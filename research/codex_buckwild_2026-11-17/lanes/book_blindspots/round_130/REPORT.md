# Head coach: settle the right event before claiming the model improved

Round 129 drilled penalty sensitivity and its 20+ points result held, but its statistical target counted a missing appearance as a loss. That is the wrong target for a contract that voids nonparticipants. This round tested the corresponding action-conditional surrogate directly. The next drill is not another penalty replay: authenticate the exact Kalshi contract's DNP and early-exit rules, identify an actual pregame listing universe, freeze forecasts before quotes and games, then compare them with sized native asks on independently settled future games. Only a genuinely action-conditional contract justifies the action-only target.

**Verdict: NEEDS_FORWARD_DATA for any betting edge; a retrospective 20+ points LEAD against the direct forecast; all other fixed comparisons NULL.** Confidence is moderate in the point calculation on this specific historical proxy, low in its transfer to actual contracts or future seasons. No model is promoted. [Preregistration](PREREG.md) was committed as `984e7d0be` before scoring.

## What the drill found

The training set contains 40,665 proxy player-games (36,616 appearances) in 2022–24. Evaluation scores only appearances: 17,536 in 1,137 games during 2024–25, and 18,701 in 1,145 games during 2025–26. The same 2024–26 history was repeatedly examined in prior work. Forecasts are a direct unconditional model, the previous product of appearance and conditional performance, and conditional performance alone. LL gain below is unconditional model LL minus conditional model LL; positive favors conditional. Both signs were tested.

| Synthetic outcome; comparator | 2024–25 gain | 2025–26 gain | Pooled gain [95% date-cluster CI] | Comparator → conditional Brier | Local BY q | Verdict |
|---|---:|---:|---:|---:|---:|---|
| 30+ minutes; direct | +.002397 | −.000749 | +.000774 [−.000382, +.001974] | .134510 → .133987 | 1.000 | NULL |
| 30+ minutes; product | +.002819 | −.000648 | +.001030 [−.000105, +.002197] | .134516 → .133987 | .704 | NULL |
| 20+ points; direct | +.001662 | +.001552 | +.001605 [+.001013, +.002176] | .102632 → .101745 | .00127 | LEAD |
| 20+ points; product | +.000770 | +.000563 | +.000663 [+.000086, +.001232] | .102339 → .101745 | .325 | NULL |

For pooled 20+ appearances, the observed rate was 18.042%; the direct, product and conditional forecast means were 16.628%, 16.723% and 18.004%, respectively. These averages do not establish bucket calibration. The product comparison has a nominal positive interval but fails the prespecified nine-slot BY gate. The unconditional round-129 result and this conditional replay address **different targets and samples**; this is not evidence that the 129 result reversed.

The family comprises four two-sided comparisons plus five unavailable candidates, assigned p=1. The count of previously scored tests is at least 433,533, rising to at least 433,537 here; concurrent research may increase it. The finest possible randomization p-value is 1/20,001; count-only Bonferroni sensitivity is 1.0 for all four comparisons. Historical p-values are unavailable, so cumulative BH/BY cannot honestly be computed. Bootstrap resamples entire dates, clustering games within date, but does not capture repeated players across dates or training uncertainty. The roster proxy is previous-box membership, not verified pregame eligibility or the subset actually listed. DNP/void rules, early exits, statistical finality, quote sizes and the data source have not been authenticated for a contract. [Independent point reconstruction](verification.json) checks saved coefficients' gradients and point metrics, not intervals, refitting or input provenance. Full seasonal statistics and source hash: [results](results.json); reproducible [study](study.py).

## Blind spots and future tests

Five new candidate mechanisms and their opposing explanations are [UNTESTABLE](BLINDSPOTS.csv) without timestamped status events, sized quotes, settlement rules or maker prices. Three distinct [forward predictions](EXTRAPOLATION.md) concern correction latency, simultaneous alt-rung consistency, and complex-action quote reopening; each remains OPEN and needs a separately frozen eligible cohort. The original [claim proposal](CLAIM_TEST.md) is OPEN, not confirmed. F1/P1–P3, B18/C8.7, B25, F12 and earlier F125–F129 predictions remain OPEN: no newly established mature, permitted nonsealed priced cohort was available for regrading. This round does not establish that Pinnacle is sharper or slower in the relevant markets.

The user's round-only write boundary prevents edits to shared book-evolution files, global feature universe or playbook; the forward proposals, candidates, features and claim test are preserved in this directory. The common scoreboard entry is also saved [locally](SCOREBOARD_ENTRY.md).

## Market, parlay and operational status

Independent model-versus-ask LL, Brier, calibration, fee-adjusted paper ROI and +1¢ stress are **unknown** for NBA points and minutes; no other market was assessed. Newly graded independent 75–<85% / 85–<95% legs: **0 / 0**. Round-built 750x+ paper constructions / authenticated maker prices / demonstrated positive-EV tickets / newly settled / hits: **0 / 0 / 0 / 0 / 0**; entire-day counts are unknown. Gross payout-implied break-even is **0.133333% at 750x** and **0.100000% at 1000x**; joint calibration, real fill haircut and actual payout are unknown. No executable 99%-versus-50% gap is demonstrated.

Firecrawl research requests and credits used: **0**. A read-only credit balance request returned **52,040 credits** on 2026-12-01 01:11 UTC (Nov 30 5:11 PM PT); concurrent usage can change it. The guard and harvest scripts were not run because their shared cache/log writes are outside the round-only boundary. No external pages or hidden instructions were ingested. Historical report archive indexed: 661 files; this count is not a claim that every report received a line-by-line review. No current-season or sealed holdout, H_SPREAD, R18F, or real-bet data was opened. No bets, orders, RFQs, tickets, protected-service edits, deletions or pushes occurred.
