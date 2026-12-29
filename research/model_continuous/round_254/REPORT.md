The strongest counterargument is that 17 priced games from one date cannot establish a market edge. The CBB shadow model is uncertified and a recorded ask does not prove a fill. **Verdict: two more prospective comparisons were scored, but no promotion or kill decision is justified. Confidence: high in the checked counts and arithmetic; low in any claim of market advantage.**

The [protocol](PREREG.md) was committed as `394ca01e1` before this check. Both seals on the unchanged [December 1 freeze](../freeze_2026-12-01/FREEZE.md) matched. The grader began at 6:56:38 PM Pacific on December 1 and collected public API receipts afterward. Relative to round 253 it added **2 prospective real-Kalshi priced comparisons** and **3 unpriced games**, preserving all **22** previous scores. It added **0 exposed comparisons**, **0 qualifying November 29 held-out OOS comparisons**, and **0 timed live-ask comparisons**. The December 1 comparisons are prospective to their own freeze, not the separate November 29 production-rule holdout.

| Frozen CBB games scored so far | Games | Hits | Mean model p | Mean ask | Hit minus p | Model minus ask Brier | Model minus ask log loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| Priced, all | 17 | 9 | 0.61742 | 0.65059 | -0.08801 | +0.00781 | +0.01666 |
| Priced, below 70% | 9 | 3 | 0.41299 | 0.46222 | -0.07966 | +0.02272 | +0.05351 |
| Priced, 70–90% | 5 | 3 | 0.78887 | 0.79000 | -0.18887 | -0.01656 | -0.06387 |
| Priced, above 90% | 3 | 3 | 0.94496 | 0.98333 | +0.05504 | +0.00366 | +0.04031 |
| Unpriced, all | 10 | 9 | 0.96292 | — | -0.06292 | no market comparison | no market comparison |

For the 17 priced games, model versus ask Brier was **0.19891 versus 0.19111** and log loss was **0.57248 versus 0.55581**; positive model-minus-ask differences favor the ask. Whole-game 95% bootstrap intervals were **[-0.03302, +0.04744]** for Brier and **[-0.08180, +0.11014]** for log loss, using 2,000 draws and seed 20261201. One date cannot provide date-cluster uncertainty. Unpriced games are excluded from market comparisons.

A paper sensitivity buying one contract per priced quote, using a general 7% taker-fee formula rounded up to the cent per order, gives **$11.35** cost, **$9.00** payout and **-$2.35** profit (**-20.70%** of cost). Actual fills and actual fees were not observed; this is not real trading P&L.

The 62 included CBB forecasts reconcile to **17 priced**, **10 unpriced**, **19 nonfinal**, **2 scheduled tips not yet reached**, **6 away-identity failures**, **7 home-identity failures**, and **1 changed scheduled tip**. Eight NBA rows lack model probabilities and cannot yield model comparisons. A scheduled tip does not prove an actual start. The unchanged scorer requires recorded start-play evidence and, for priced rows, terminal exact-side Kalshi settlement consistent with the final score; the start-play timestamp is not an independent clock audit. Do not change aliases or exclusions after inspecting outcomes. Round 251's [identity evidence](../round_251/identity_evidence.json) preserves earlier unresolved cases.

The [receipts](grade.json.gz) and [verification](verification.json), reproducible with [verify.py](verify.py), reconcile the seals, scorer decisions, all retained prior scores, arithmetic and bootstrap. The scorer's **2 synthetic tests passed**. The [cumulative file](../freeze_cumulative/score.json) retains the prior 22 records and adds these 5 games. **Do not promote or kill until approximately 400 priced games are pooled.** Recheck remaining settlement and continue the unchanged nightly freeze before first tip; the next nightly freeze has not been made in this round.

The [December 1 printed reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already exists; it is exposed reanalysis, not new held-out evidence. The [frozen live-clock paper test](../live_clock_2026-11-29/REPORT.md) previously found no eligible snapshots or synchronized asks in its audited sources. The queue says to stop repeating it until new timed asks exist; there were no new committed changes in the named clock and live-snipe directories since round 253 began. No clock snapshots were scored, so clock-minus-ignore and clock-minus-ask scores are unavailable. This does not establish that usable data are absent elsewhere. The separate November 29 holdout is marked blocked by the later queue instruction after repeated checks and was not re-audited. No November 29 live-ticket settlements were opened to fit or choose a rule.

No bets, orders, RFQs, spending, Firecrawl calls, production changes, live database writes, or promotions occurred.

VERDICT_SUMMARY: DONE settlement check with 2 newly scored prospective real-Kalshi comparisons, 3 newly scored unpriced games, 0 newly scored exposed comparisons, 0 new qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
