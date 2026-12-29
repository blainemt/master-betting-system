# Round 1290 — two newly verified frozen CBB games

Coach: Round 1289 produced no score. Progress requires newly settled, independently verified forecasts, not another look at exhausted samples. This round scores two new games under the frozen rule; it does not test a new coaching coefficient.

The December 2 home-winner YES freeze produced **two newly verified priced games**: Utah lost to California 74–78 and Southern Miss lost to Tulane 84–94. Pregame forecasts, recorded asks, actual start evidence, native contract identities and finalized settlement were independently reconciled. This is prospective paper evidence; a recorded ask is not a demonstrated fill. The status gate and preregistration were committed as `1533ac415` before outcomes were read. [Preregistration](PREREG.md), [status gate](gate.json), [receipts](delta.json.gz), [verification](verify_delta.log), and [analysis](analysis.json).

| New CBB home-winner YES increment | n / hits | Mean model / ask | Model / ask Brier | Model / ask log loss | Hit minus model p |
|---|---:|---:|---:|---:|---:|
| All verified | 2 / 0 | 43.47% / 54.00% | 0.27021 / 0.29250 | 0.71705 / 0.77866 | −43.47 pp |
| Model p below 70% | 1 / 0 | 14.96% / 51.00% | 0.02238 / 0.26010 | 0.16206 / 0.71335 | −14.96 pp |
| Model p 70–90% | 1 / 0 | 71.97% / 57.00% | 0.51803 / 0.32490 | 1.27205 / 0.84397 | −71.97 pp |
| Model p above 90% | 0 | — | — | — | — |

The two-sided exact game-level sign-flip p-values, Holm-adjusted across Brier and log loss, are **1.00 for each**. Two games on one date cannot establish a market edge. The original 2,000-draw game bootstrap is highly discrete and offers no meaningful date-level uncertainty at this size; it is saved as descriptive output only. Buying one hypothetical contract per game at the recorded asks plus a fixed 2-cent fee loses **$1.12 on $1.12 outlay (−100%)**; no fill is established. No previously scored games were pooled or rescored.

Of five finalized candidates, the automated grader rejected game 401906763 for unverified market team and 401917955 for ticker mismatch. Independent verification rejected 401906795 because the forecast and freeze home names differ. Retain all three exclusions until resolved under the existing protocol. A cross-lane handoff marks both newly accepted games as scored. The next shared status poll is no earlier than **9:05:19 PM Pacific December 2**, or 30 minutes after any later poll.

The two fixed comparisons were registered in the exposed-look ledger under `cbb_dec2_20261202_homeyes_increment_games_401918058_401919008`; the ledger's approximate interval-based method is unavailable for this two-game sample. The exact Holm-adjusted results above are the prespecified inference. The sample is too small for promotion, and the frozen rule requires roughly 400 pooled priced games before a promotion or kill decision. New 750x+ paper tickets / verified payouts / hits: **0 / 0 / 0**. No model was promoted and no bets, orders, RFQs or pushes were made.
