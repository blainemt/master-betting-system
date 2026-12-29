The strongest counterargument is that 26 priced games from one night cannot establish a betting edge. The CBB shadow model is uncertified, the recorded asks do not prove fills, and the paired uncertainty intervals cross zero. **Verdict: continue the frozen paper test; do not change the model. Confidence: high in the verified counts and arithmetic, low in generalizing the result.**

The [protocol](PREREG.md) was written before the outcome check. At **8:30:33 PM Pacific on December 1**, after the queue's 30-minute polling interval, the unchanged round 246 grading rules identified **5 newly scored prospective real-Kalshi comparisons** and **0 newly scored unpriced games**, retaining all **32** prior scores. These five home-winner YES sides produced **1 hit**, mean model p **0.52940**, mean ask **0.65000**, model versus ask Brier **0.20109 versus 0.29782**, and log loss **0.58692 versus 0.78040**. This December 1 cohort is prospective to its own freeze; it is not the separate November 29 holdout.

| Cumulative CBB games | Games | Hits | Mean model p | Mean ask | Hit minus p | Model minus ask Brier | Model minus ask log loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| Priced, all | 26 | 13 | 0.61032 | 0.66308 | -0.11032 | -0.00712 | -0.01072 |
| Priced, below 70% | 15 | 4 | 0.43554 | 0.51000 | -0.16887 | -0.01101 | -0.01642 |
| Priced, 70–90% | 7 | 5 | 0.78744 | 0.80857 | -0.07316 | -0.00439 | -0.02072 |
| Priced, above 90% | 4 | 4 | 0.95580 | 0.98250 | +0.04420 | +0.00268 | +0.02812 |
| Unpriced, all | 11 | 10 | 0.96530 | — | -0.05621 | no market comparison | no market comparison |

For priced games the model and ask Brier scores were **0.18109 and 0.18822**, and log losses were **0.53218 and 0.54290**. Negative model-minus-ask differences favor the model. Whole-game 95% bootstrap intervals for those differences were **[-0.04473, +0.02824]** for Brier and **[-0.09557, +0.06862]** for log loss, using 2,000 draws and seed 20261201. A single date cannot support date-cluster uncertainty. The fixed one-contract paper fee sensitivity gives **$17.68** cost, **$13.00** payout, and **-$4.68** profit, or **-26.47%**; actual fills and fees were not observed. Unpriced games are excluded from market comparisons.

The **62** included CBB forecasts reconcile to **26 priced**, **11 unpriced**, **5 nonfinal**, **1 final with a nonterminal market**, **9 away-identity failures**, **9 home-identity failures**, and **1 changed scheduled tip**. One previously rejected away-identity mismatch was checked again but is counted only once. Eight NBA rows have no model probability. The start-play timestamp is not an independent clock audit.

The [compact delta and receipts](delta.json.gz), [independent verification](verification.json), and [cumulative score](../freeze_cumulative/score.json) preserve the checks. The verifier checks both freeze hashes, previously scored rows, game and contract identities, start and observation times, terminal settlement, paired metrics, fee arithmetic and bootstrap calculations. All 32 earlier rows and five new rows were reconciled against the updated cumulative file. Four existing scorer and polling-gate tests passed. An initial combined test invocation lacked the scorer directory on Python's import path; it passed when rerun with the correct path.

The November 29 holdout remains blocked under the later queue instruction; **0 newly qualifying November 29 held-out OOS comparisons** were scored. The [December 1 printed reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already exists. The frozen clock paper test remains stopped under the later queue instruction pending new synchronized timed asks: **0 timed live-ask comparisons** were scored. No November 29 live-ticket settlements were opened to fit or choose a rule. CURRENT 6's grade file was byte-identical to round 267, so it was not rescored.

Next, check remaining terminal games no earlier than **9:00:34 PM Pacific**, and only update the cumulative score if a newly priced game qualifies. Continue the same frozen rule for nightly cohorts; do not promote or kill before approximately **400 priced games** are pooled. No models or policies were promoted; no bets, orders, RFQs, spending, Firecrawl calls, production changes, or live-database writes occurred.

VERDICT_SUMMARY: DONE with 5 newly scored prospective real-Kalshi comparisons, 0 newly scored unpriced games, 0 newly scored exposed comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
