# Round 27838 — backup-goalie prior: invalid participation cohort

## Head-coach review

R27837's completion/interception joint model improved log loss but not Brier on exposed, unpriced history. That is not a market edge. Across the recent rounds, repeated box-score experiments and weak baselines have made the program look busier than its evidence warrants. This round repeated a different mistake: it assumed that the archive's nonstarter flag means the goalie actually played. It does not establish that. The next drill is source-level participation custody before registering any future relief-goalie test, subject to the look ledger. Individual substantive critiques of all prior rounds remain unfinished.

## Result and source failure

The [preregistered](PREREG.md) equation compared two fixed 50% beta priors for the chance of at least ten saves: baseline prior strength 1, candidate strength 4. It used at most ten strictly earlier listed nonstarter rows per goalie, minimum one, with 2022–23 history and 2023–24 and 2024–25 evaluation. The registered source selection retained **5,200 listed nonstarter rows in 2,624 games**: 2,596 and 2,604 rows in the respective seasons. Mean prior history was 9.67 rows.

After scoring, a source-integrity count found **4,938 of all 5,247 listed nonstarter rows in the two evaluation seasons had zero shots against**, and 309 had positive shots against. Zero shots alone does not prove a goalie did not play; however, the compact archive has no time-on-ice or participation indicator. A nonstarter can be listed as a backup without entering, so the source cannot establish the preregistration's claimed actual-relief-appearance cohort. This is an eligibility failure. The original source check and synthetic tests were insufficient: checking `starter=false` verifies roster designation, not participation. **Do not interpret this as performance conditional on relief play, or as evidence for or against a relief-goalie prior.** No rows were filtered after discovery and the study was not rerun.

| Metric on selected listed rows | Baseline | Candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.040037 | 0.056534 | +0.016497 | [+0.015504, +0.017483] | 0.000400 |
| Log loss | 0.180873 | 0.251225 | +0.070352 | [+0.065024, +0.075585] | 0.000400 |

These are the registered arithmetic on the invalid selected rows, not valid inference for the intended cohort. The candidate averaged **17.59%**, baseline **8.37%**, and the recorded 10-save event occurred **3.50%**. The candidate's 70–90% band had zero rows. The 5,000-draw bootstrap resampled whole games, and two-test Holm adjustment covers only these comparisons; it does not address repeated goalies, common dates, data custody, or the wider adaptive search. No Kalshi price, fees, fill, pregame roster or settlement rules were matched; market log loss, paper ROI and tradable edge are unavailable. No promotion or live wiring.

## Custody, scoreboard and verification

The protocol and [planned look](../../codex_manager/look_ledger/NHL_R27838_RELIEF_PRIOR_LOOK.jsonl) were committed as `8d89ab0fb` before outcome scoring; [implementation and synthetic tests](test_study.py) were committed as `53ba53ecd`. Three synthetic tests passed for earlier histories, duplicates and starter exclusion, boundary stopping, and deterministic game-cluster calculations. They do not test participation provenance. Source hash matched before and after the single score, and [results.json](results.json) preserves the output. The [scored ledger entry](../../codex_manager/look_ledger/NHL_R27838_RELIEF_PRIOR_SCORED.jsonl) explicitly records the invalid cohort and still counts this as a look; closed starter samples remain closed. The score runner refuses a second score.

The [scoreboard entry](SCOREBOARD_ENTRY.md) labels the invalid cohort rather than adding it as a relief-goalie performance result. No priced 750x+ ticket, fill-adjusted joint chance or new paper hit was produced; fair pre-fee break-even is 0.1333% at 750x and 0.1000% at 1000x. Existing market/ROI figures are unchanged. Broad regrading and individual reviews of every earlier report were not performed in this single-item round. Previously completed clock, NHL v3 and player-line reliability work is documented in R27761, R27760 and alt-line lane R74. The as-of A1/A3/A4 preregistration remains formally unfit and unscored under its existing gates.

No fwd_dec3 gate was checked; no sealed outcomes, live databases, real-bet data, placement code or protected process was accessed, and no orders were placed. Available disk fell to about 7.2 GiB, below the requested 25 GiB threshold. This round produced no bulky completed derived artifact suitable for compression; its active process log is in use. No files were deleted or other processes' files modified.
